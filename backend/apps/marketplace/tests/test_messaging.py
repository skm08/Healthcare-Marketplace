from io import BytesIO
from types import SimpleNamespace

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from apps.marketplace import models as m
from apps.marketplace.serializers import ConversationSerializer

pytestmark = pytest.mark.django_db


def make_conversation(actors):
    first, second = sorted([actors["patient"], actors["doctor"]], key=lambda user: user.pk)
    return m.Conversation.objects.create(first=first, second=second)


def test_read_cursor_only_marks_received_messages_through_requested_id(actors, client):
    conversation = make_conversation(actors)
    received_before = m.Message.objects.create(
        conversation=conversation, sender=actors["doctor"], text="First"
    )
    m.Message.objects.create(conversation=conversation, sender=actors["patient"], text="Reply")
    received_after = m.Message.objects.create(
        conversation=conversation, sender=actors["doctor"], text="Later"
    )
    client.force_authenticate(actors["patient"])

    response = client.post(
        reverse("conversation-read", kwargs={"pk": conversation.pk}),
        {"through": received_before.pk},
        format="json",
    )

    assert response.status_code == 200
    conversation.refresh_from_db()
    assert conversation.first_read_message_id == received_before.pk
    payload = ConversationSerializer(
        conversation, context={"request": SimpleNamespace(user=actors["patient"])}
    ).data
    assert payload["unread_count"] == 1

    response = client.post(
        reverse("conversation-read", kwargs={"pk": conversation.pk}),
        {"through": received_after.pk},
        format="json",
    )
    assert response.status_code == 200
    conversation.refresh_from_db()
    assert conversation.first_read_message_id == received_after.pk


def test_read_cursor_rejects_message_sent_by_reader(actors, client):
    conversation = make_conversation(actors)
    own_message = m.Message.objects.create(conversation=conversation, sender=actors["patient"], text="Mine")
    client.force_authenticate(actors["patient"])

    response = client.post(
        reverse("conversation-read", kwargs={"pk": conversation.pk}),
        {"through": own_message.pk},
        format="json",
    )

    assert response.status_code == 400
    conversation.refresh_from_db()
    assert conversation.first_read_message_id == 0


def test_nonparticipant_cannot_open_conversation_or_download_message(actors, client):
    conversation = make_conversation(actors)
    message = m.Message.objects.create(conversation=conversation, sender=actors["doctor"], text="Private")
    client.force_authenticate(actors["other"])

    response = client.get(reverse("conversation-messages", kwargs={"pk": conversation.pk}))
    assert response.status_code == 404
    response = client.get(
        reverse("conversation-image", kwargs={"pk": conversation.pk}), {"message": message.pk}
    )
    assert response.status_code == 404


def test_conversation_create_text_image_incremental_polling_and_dashboard_unread(actors, client):
    client.force_authenticate(actors["patient"])
    response = client.post(reverse("conversation-list"), {"recipient": actors["doctor"].pk}, format="json")
    assert response.status_code == 201
    conversation_id = response.data["id"]
    assert response.data["unread_count"] == 0

    client.force_authenticate(actors["doctor"])
    response = client.post(
        reverse("conversation-messages", kwargs={"pk": conversation_id}), {"text": "Reply"}, format="json"
    )
    assert response.status_code == 201
    first_id = response.data["id"]

    image = BytesIO()
    Image.new("RGB", (8, 8), color="blue").save(image, format="PNG")
    upload = SimpleUploadedFile("coordination.png", image.getvalue(), content_type="image/png")
    response = client.post(
        reverse("conversation-messages", kwargs={"pk": conversation_id}),
        {"text": "", "image": upload},
        format="multipart",
    )
    assert response.status_code == 201
    image_message_id = response.data["id"]
    assert response.data["image_url"].endswith(f"?message={image_message_id}")
    response = client.get(
        reverse("conversation-image", kwargs={"pk": conversation_id}), {"message": image_message_id}
    )
    assert response.status_code == 200
    assert b"".join(response.streaming_content)

    client.force_authenticate(actors["patient"])
    response = client.get(
        reverse("conversation-messages", kwargs={"pk": conversation_id}), {"after": first_id}
    )
    assert response.data["count"] == 1
    assert response.data["results"][0]["id"] == image_message_id
    response = client.get("/api/v1/dashboard/")
    assert response.data["unread_messages"] == 2

    response = client.post(
        reverse("conversation-read", kwargs={"pk": conversation_id}),
        {"through": image_message_id},
        format="json",
    )
    assert response.status_code == 200
    response = client.get(reverse("conversation-list"))
    assert response.data["results"][0]["unread_count"] == 0

    response = client.post(reverse("conversation-list"), {"recipient": actors["other"].pk}, format="json")
    assert response.status_code == 400
