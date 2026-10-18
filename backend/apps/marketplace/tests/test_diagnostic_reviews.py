from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.marketplace import models as m

pytestmark = pytest.mark.django_db


def completed_booking(patient, diagnostic, *, status="completed"):
    return m.DiagnosticBooking.objects.create(
        patient=patient,
        test=diagnostic,
        preferred_at=timezone.now() - timedelta(days=1),
        price=Decimal("450.00"),
        turnaround_hours=24,
        requires_sample=True,
        status=status,
    )


def test_patient_can_review_only_own_completed_center_booking(actors, diagnostic, client):
    booking = completed_booking(actors["patient"], diagnostic)
    client.force_authenticate(actors["patient"])

    response = client.post(
        reverse("diagnostic-review-list"),
        {"booking": booking.pk, "rating": 5, "text": "Clear service and helpful staff."},
        format="json",
    )

    assert response.status_code == 201
    assert response.data["status"] == "pending"
    review = m.DiagnosticReview.objects.get(booking=booking)
    assert review.status == "pending"
    assert response.data["patient_name"] == "Verified customer"
    assert (
        client.post(
            reverse("diagnostic-review-list"),
            {"booking": booking.pk, "rating": 4, "text": "A second review"},
            format="json",
        ).status_code
        == 400
    )


def test_center_review_rejects_nonpatient_uncompleted_or_foreign_booking(actors, diagnostic, client):
    booking = completed_booking(actors["patient"], diagnostic, status="confirmed")
    client.force_authenticate(actors["patient"])
    payload = {"booking": booking.pk, "rating": 5, "text": "Not completed yet."}
    assert client.post(reverse("diagnostic-review-list"), payload, format="json").status_code == 400

    booking.status = "completed"
    booking.save(update_fields=["status"])
    client.force_authenticate(actors["other"])
    assert client.post(reverse("diagnostic-review-list"), payload, format="json").status_code == 400

    client.force_authenticate(actors["center"])
    assert client.post(reverse("diagnostic-review-list"), payload, format="json").status_code == 403


def test_only_published_center_reviews_are_public_and_update_center_rating(actors, diagnostic, client):
    booking = completed_booking(actors["patient"], diagnostic)
    review = m.DiagnosticReview.objects.create(
        booking=booking, rating=4, text="Fictional approved feedback.", status="published"
    )

    response = client.get(reverse("diagnostic-review-list"), {"center": diagnostic.provider_id})
    assert response.status_code == 200
    assert [row["id"] for row in response.data["results"]] == [review.pk]

    provider = client.get(reverse("provider-detail", kwargs={"pk": diagnostic.provider_id}))
    assert provider.data["average_rating"] == 4.0
    assert provider.data["review_count"] == 1

    pending_booking = completed_booking(actors["other"], diagnostic)
    m.DiagnosticReview.objects.create(booking=pending_booking, rating=1, status="pending")
    public_rows = client.get(reverse("diagnostic-review-list"), {"center": diagnostic.provider_id})
    assert public_rows.data["count"] == 1

    client.force_authenticate(actors["other"])
    own_rows = client.get(reverse("diagnostic-review-list"), {"booking": pending_booking.pk})
    assert own_rows.data["count"] == 1
    assert own_rows.data["results"][0]["status"] == "pending"
