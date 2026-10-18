from datetime import timedelta
from unittest.mock import patch

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.marketplace import models as m

pytestmark = pytest.mark.django_db


def completed_appointment(patient, provider, chamber):
    starts_at = timezone.now() - timedelta(hours=1)
    return m.Appointment.objects.create(
        patient=patient,
        provider=provider,
        chamber=chamber,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(minutes=15),
        status="completed",
        fee=chamber.fee,
        expires_at=starts_at,
    )


def test_only_authoring_doctor_can_create_record_and_correction_keeps_revision(actors, chamber, client):
    appointment = completed_appointment(actors["patient"], chamber.provider, chamber)
    client.force_authenticate(actors["doctor"])

    response = client.post(
        reverse("record-list"),
        {"appointment": appointment.pk, "summary": "Initial summary", "findings": "Finding"},
        format="json",
    )

    assert response.status_code == 201
    record = m.MedicalRecord.objects.get(appointment=appointment)
    assert m.AuditEvent.objects.filter(action="record.create", object_id=record.pk).exists()
    response = client.patch(
        reverse("record-detail", kwargs={"pk": record.pk}),
        {"summary": "Corrected summary", "correction_reason": "Typographical correction"},
        format="json",
    )
    assert response.status_code == 200
    record.refresh_from_db()
    assert record.summary == "Corrected summary"
    revision = record.revisions.get()
    assert revision.previous["summary"] == "Initial summary"
    assert revision.reason == "Typographical correction"


def test_record_create_and_access_audit_are_atomic(actors, chamber, client):
    appointment = completed_appointment(actors["patient"], chamber.provider, chamber)
    client.force_authenticate(actors["doctor"])

    with patch("apps.marketplace.serializers.audit", side_effect=RuntimeError("audit unavailable")):
        with pytest.raises(RuntimeError, match="audit unavailable"):
            client.post(
                reverse("record-list"),
                {"appointment": appointment.pk, "summary": "Must roll back"},
                format="json",
            )

    assert not m.MedicalRecord.objects.filter(appointment=appointment).exists()


def test_patient_record_access_is_scoped_and_diagnostic_center_is_denied(actors, chamber, client):
    appointment = completed_appointment(actors["patient"], chamber.provider, chamber)
    record = m.MedicalRecord.objects.create(appointment=appointment, summary="Private summary")

    client.force_authenticate(actors["other"])
    response = client.get(reverse("record-detail", kwargs={"pk": record.pk}))
    assert response.status_code == 404

    client.force_authenticate(actors["center"])
    response = client.get(reverse("record-list"))
    assert response.status_code == 200
    assert response.data["count"] == 0

    client.force_authenticate(actors["patient"])
    response = client.get(reverse("record-detail", kwargs={"pk": record.pk}))
    assert response.status_code == 200
    assert response["Cache-Control"] == "no-store"
    assert m.AuditEvent.objects.filter(
        actor=actors["patient"], action="record.read", object_id=record.pk
    ).exists()
