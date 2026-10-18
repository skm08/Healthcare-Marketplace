from datetime import timedelta
from decimal import Decimal
from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from apps.marketplace import models as m

pytestmark = pytest.mark.django_db


def test_public_provider_filters_slots_and_doctor_follow_toggle(actors, chamber, client, future):
    response = client.get(
        reverse("provider-list"),
        {"role": "doctor", "district": "dha", "specialty": "", "verified": "true", "max_fee": "600"},
    )
    assert response.status_code == 200
    assert [provider["id"] for provider in response.data["results"]] == [chamber.provider_id]

    response = client.get(
        reverse("chamber-slots", kwargs={"pk": chamber.pk}), {"date": future.date().isoformat()}
    )
    assert response.status_code == 200
    assert response.data["slots"]

    client.force_authenticate(actors["doctor"])
    follow_url = reverse("provider-follow", kwargs={"pk": actors["doctor2"].provider_profile.pk})
    assert client.post(follow_url).data["following"] is True
    assert client.post(follow_url).data["following"] is False


def test_doctor_experience_chamber_and_schedule_are_owner_scoped(actors, chamber, client):
    client.force_authenticate(actors["doctor"])
    response = client.post(
        reverse("experience-list"),
        {
            "institution": "Fictional Medical College",
            "designation": "Consultant",
            "start_date": "2020-01-01",
            "end_date": "2024-01-01",
            "current": False,
            "description": "Fictional work history",
        },
        format="json",
    )
    assert response.status_code == 201
    experience_id = response.data["id"]
    response = client.post(
        reverse("schedule-list"),
        {"chamber": chamber.pk, "weekday": 0, "start_time": "09:00", "end_time": "10:00", "active": True},
        format="json",
    )
    assert response.status_code == 400
    response = client.post(
        reverse("schedule-list"),
        {"chamber": chamber.pk, "weekday": 0, "start_time": "21:00", "end_time": "22:00", "active": True},
        format="json",
    )
    assert response.status_code == 201

    client.force_authenticate(actors["doctor2"])
    response = client.patch(
        reverse("experience-detail", kwargs={"pk": experience_id}),
        {"description": "Unauthorized edit"},
        format="json",
    )
    assert response.status_code == 403
    assert m.Experience.objects.get(pk=experience_id).description == "Fictional work history"


def test_credential_upload_is_sanitized_private_and_owner_scoped(actors, client):
    content = BytesIO()
    Image.new("RGB", (8, 8), color="white").save(content, format="PNG")
    upload = SimpleUploadedFile("qualification.png", content.getvalue(), content_type="image/png")
    client.force_authenticate(actors["doctor"])
    response = client.post(
        reverse("credential-list"), {"kind": "Fictional qualification", "file": upload}, format="multipart"
    )
    assert response.status_code == 201
    credential_id = response.data["id"]
    provider = actors["doctor"].provider_profile
    provider.refresh_from_db()
    assert provider.verification == "pending"

    response = client.get(reverse("credential-download", kwargs={"pk": credential_id}))
    assert response.status_code == 200
    assert response["Cache-Control"] == "no-store"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert b"".join(response.streaming_content)

    client.force_authenticate(actors["doctor2"])
    assert client.get(reverse("credential-detail", kwargs={"pk": credential_id})).status_code == 404
    assert client.get(reverse("credential-download", kwargs={"pk": credential_id})).status_code == 404


def test_patient_appointment_api_confirm_check_in_complete_and_review(actors, chamber, client, future):
    client.force_authenticate(actors["patient"])
    response = client.post(
        reverse("appointment-list"), {"chamber": chamber.pk, "starts_at": future.isoformat()}, format="json"
    )
    assert response.status_code == 201
    appointment_id = response.data["id"]
    assert response.data["fee"] == "500.00"
    response = client.get(reverse("appointment-list"))
    assert response.data["count"] == 1

    client.force_authenticate(actors["doctor"])
    transition_url = reverse("appointment-transition", kwargs={"pk": appointment_id})
    assert client.post(transition_url, {"status": "confirmed"}, format="json").status_code == 200
    starts_at = timezone.now() - timedelta(minutes=2)
    m.Appointment.objects.filter(pk=appointment_id).update(
        starts_at=starts_at, ends_at=starts_at + timedelta(minutes=15)
    )

    client.force_authenticate(actors["patient"])
    response = client.post(reverse("appointment-check-in", kwargs={"pk": appointment_id}), {}, format="json")
    assert response.status_code == 200
    assert response.data["serial"] == 1
    queue = m.ServiceQueue.objects.get(pk=response.data["queue"])
    response = client.get(reverse("queue-detail", kwargs={"pk": queue.pk}))
    assert response.data["entries"][0]["serial"] == 1

    client.force_authenticate(actors["doctor"])
    assert client.post(transition_url, {"status": "completed"}, format="json").status_code == 200
    assert m.QueueEntry.objects.get(appointment_id=appointment_id).status == "completed"

    client.force_authenticate(actors["patient"])
    response = client.post(
        reverse("review-list"),
        {"appointment": appointment_id, "rating": 5, "text": "Clear communication"},
        format="json",
    )
    assert response.status_code == 201
    assert response.data["status"] == "pending"


def test_diagnostic_center_api_booking_check_in_and_completion(actors, client):
    starts_at = timezone.now() + timedelta(hours=3)
    client.force_authenticate(actors["center"])
    response = client.post(
        reverse("test-list"),
        {
            "name": "Fictional CBC",
            "category": "Blood",
            "price": "450.00",
            "turnaround_hours": 24,
            "requires_sample": False,
            "available": True,
        },
        format="json",
    )
    assert response.status_code == 201
    test_id = response.data["id"]

    client.force_authenticate(actors["center2"])
    response = client.patch(reverse("test-detail", kwargs={"pk": test_id}), {"price": "1.00"}, format="json")
    assert response.status_code == 403
    assert m.DiagnosticTest.objects.get(pk=test_id).price == Decimal("450.00")

    client.force_authenticate(actors["patient"])
    response = client.post(
        reverse("diagnostic-booking-list"),
        {"test": test_id, "preferred_at": starts_at.isoformat()},
        format="json",
    )
    assert response.status_code == 201
    booking_id = response.data["id"]
    assert response.data["price"] == "450.00"

    client.force_authenticate(actors["center"])
    transition_url = reverse("diagnostic-booking-transition", kwargs={"pk": booking_id})
    assert client.post(transition_url, {"status": "confirmed"}, format="json").status_code == 200

    client.force_authenticate(actors["patient"])
    checkin_url = reverse("diagnostic-booking-check-in", kwargs={"pk": booking_id})
    response = client.post(checkin_url, {}, format="json")
    assert response.status_code == 200
    entry_id = response.data["id"]
    assert m.QueueEntry.objects.get(pk=entry_id).serial == 1

    client.force_authenticate(actors["center"])
    assert client.post(transition_url, {"status": "in_service"}, format="json").status_code == 200
    assert client.post(transition_url, {"status": "completed"}, format="json").status_code == 200
    assert m.QueueEntry.objects.get(pk=entry_id).status == "completed"

    client.force_authenticate(actors["patient"])
    response = client.get(reverse("diagnostic-booking-list"))
    assert response.data["results"][0]["status"] == "completed"
