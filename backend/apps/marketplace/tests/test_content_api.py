from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.marketplace import models as m

pytestmark = pytest.mark.django_db


def test_post_owner_moderation_and_non_owner_access(actors, client):
    client.force_authenticate(actors["patient"])
    response = client.post(reverse("post-list"), {"text": "Patient education post"}, format="json")
    assert response.status_code == 201
    post_id = response.data["id"]
    assert response.data["status"] == "pending"

    client.force_authenticate(actors["other"])
    assert client.get(reverse("post-detail", kwargs={"pk": post_id})).status_code == 404
    assert (
        client.patch(
            reverse("post-detail", kwargs={"pk": post_id}), {"text": "Hijacked"}, format="json"
        ).status_code
        == 404
    )

    client.force_authenticate(actors["patient"])
    response = client.patch(
        reverse("post-detail", kwargs={"pk": post_id}), {"text": "Revised education post"}, format="json"
    )
    assert response.status_code == 200
    assert response.data["status"] == "pending"
    assert client.delete(reverse("post-detail", kwargs={"pk": post_id})).status_code == 204
    assert m.Post.objects.get(pk=post_id).status == "removed"


def test_doctor_post_reaction_comments_and_reports(actors, client):
    post = m.Post.objects.create(author=actors["doctor"], text="General health education", status="published")
    client.force_authenticate(actors["patient"])

    react_url = reverse("post-react", kwargs={"pk": post.pk})
    assert client.post(react_url).data["liked"] is True
    assert client.post(react_url).data["liked"] is False

    comments_url = reverse("post-comments", kwargs={"pk": post.pk})
    response = client.post(comments_url, {"text": "Thank you"}, format="json")
    assert response.status_code == 201
    assert response.data["published"] is False
    assert client.get(comments_url).data["count"] == 0

    response = client.post(
        reverse("post-report", kwargs={"pk": post.pk}), {"reason": "Needs clinical review"}, format="json"
    )
    assert response.status_code == 201
    assert m.ContentReport.objects.filter(post=post, reporter=actors["patient"]).exists()


def test_only_currently_active_sponsored_ads_are_public(client):
    now = timezone.now()
    active = m.Advertisement.objects.create(
        title="Sponsored diagnostics",
        image="ads/fictional.jpg",
        destination_url="https://example.test/",
        placement="doctors",
        starts_at=now - timedelta(days=1),
        ends_at=now + timedelta(days=1),
    )
    m.Advertisement.objects.create(
        title="Expired",
        image="ads/expired.jpg",
        placement="doctors",
        starts_at=now - timedelta(days=2),
        ends_at=now - timedelta(days=1),
    )

    response = client.get(reverse("advertisement-list"), {"placement": "doctors"})
    assert response.status_code == 200
    assert [ad["id"] for ad in response.data["results"]] == [active.pk]
    assert response.data["results"][0]["sponsored"] is True
