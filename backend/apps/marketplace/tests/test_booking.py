from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.marketplace import models as m
from apps.marketplace import services as svc

pytestmark = pytest.mark.django_db


def test_booking_reservation_cancellation_preserves_history(actors, chamber, future):
    appointment = svc.book_appointment(actors["patient"], chamber.pk, future)
    assert appointment.fee == Decimal(chamber.fee)
    assert m.Reservation.objects.filter(appointment=appointment).exists()
    with pytest.raises(ValidationError):
        svc.book_appointment(actors["other"], chamber.pk, future)
    svc.transition_appointment(actors["patient"], appointment.pk, "cancelled")
    assert not m.Reservation.objects.filter(appointment=appointment).exists()
    replacement = svc.book_appointment(actors["other"], chamber.pk, future)
    assert replacement.pk != appointment.pk
    appointment.refresh_from_db()
    assert appointment.status == "cancelled"


def test_direct_appointment_completion_closes_existing_queue_entry(actors, chamber):
    now = timezone.now()
    appointment = m.Appointment.objects.create(
        patient=actors["patient"],
        provider=chamber.provider,
        chamber=chamber,
        starts_at=now - timedelta(hours=1),
        ends_at=now - timedelta(minutes=30),
        status="confirmed",
        fee=chamber.fee,
        expires_at=now + timedelta(days=1),
    )
    queue = m.ServiceQueue.objects.create(
        provider=chamber.provider,
        chamber=chamber,
        date=now.date(),
        key="direct-appointment-completion",
    )
    entry = m.QueueEntry.objects.create(
        queue=queue, patient=actors["patient"], appointment=appointment, serial=1
    )

    svc.transition_appointment(actors["doctor"], appointment.pk, "completed")

    entry.refresh_from_db()
    assert entry.status == "completed"
    assert entry.finished_at is not None


def test_direct_diagnostic_completion_closes_existing_queue_entry(actors, diagnostic):
    now = timezone.now()
    booking = m.DiagnosticBooking.objects.create(
        patient=actors["patient"],
        test=diagnostic,
        preferred_at=now - timedelta(minutes=30),
        price=diagnostic.price,
        turnaround_hours=diagnostic.turnaround_hours,
        requires_sample=diagnostic.requires_sample,
        status="in_service",
    )
    queue = m.ServiceQueue.objects.create(
        provider=diagnostic.provider,
        date=now.date(),
        category=diagnostic.category,
        key="direct-diagnostic-completion",
    )
    entry = m.QueueEntry.objects.create(
        queue=queue, patient=actors["patient"], diagnostic_booking=booking, serial=1, status="in_service"
    )

    svc.transition_diagnostic(actors["center"], booking.pk, "completed")

    entry.refresh_from_db()
    assert entry.status == "completed"
    assert entry.finished_at is not None


def test_future_diagnostic_booking_cannot_be_marked_no_show(actors, diagnostic, future):
    booking = m.DiagnosticBooking.objects.create(
        patient=actors["patient"],
        test=diagnostic,
        preferred_at=future,
        price=diagnostic.price,
        turnaround_hours=diagnostic.turnaround_hours,
        requires_sample=diagnostic.requires_sample,
        status="confirmed",
    )

    with pytest.raises(ValidationError, match="future diagnostic booking"):
        svc.transition_diagnostic(actors["center"], booking.pk, "no_show")

    booking.refresh_from_db()
    assert booking.status == "confirmed"


@pytest.mark.parametrize(
    "condition",
    [
        "pending",
        "rejected",
        "suspended",
        "inactive_provider",
        "inactive_chamber",
        "past",
        "off_grid",
        "outside_horizon",
    ],
)
def test_booking_invalid_conditions(actors, chamber, future, condition):
    provider = chamber.provider
    if condition in ["pending", "rejected", "suspended"]:
        provider.verification = condition
        provider.save()
    elif condition == "inactive_provider":
        provider.user.is_active = False
        provider.user.save()
    elif condition == "inactive_chamber":
        chamber.active = False
        chamber.save()
    elif condition == "past":
        future = timezone.now() - timedelta(days=1)
    elif condition == "off_grid":
        future += timedelta(minutes=1)
    else:
        future += timedelta(days=200)
    with pytest.raises(ValidationError):
        svc.book_appointment(actors["patient"], chamber.pk, future)


def test_patient_role_required(actors, chamber, future):
    with pytest.raises(PermissionDenied):
        svc.book_appointment(actors["doctor"], chamber.pk, future)


def test_cross_chamber_conflict(actors, chamber, future):
    other = m.Chamber.objects.create(
        provider=chamber.provider,
        name="Other",
        address="Dhaka",
        district="Dhaka",
        fee="800",
        duration_minutes=30,
    )
    m.Schedule.objects.create(chamber=other, weekday=future.weekday(), start_time="10:00", end_time="12:00")
    svc.book_appointment(actors["patient"], chamber.pk, future + timedelta(minutes=15))
    with pytest.raises(ValidationError):
        svc.book_appointment(actors["other"], other.pk, future)


def test_expiry_command_and_book_reuse(actors, chamber, future):
    appointment = svc.book_appointment(actors["patient"], chamber.pk, future)
    m.Appointment.objects.filter(pk=appointment.pk).update(expires_at=timezone.now() - timedelta(seconds=1))
    call_command("expire_reservations")
    appointment.refresh_from_db()
    assert appointment.status == "cancelled"
    assert not m.Reservation.objects.filter(appointment=appointment).exists()
    svc.book_appointment(actors["other"], chamber.pk, future)


@pytest.mark.parametrize(
    "actor,target,exception",
    [
        ("other", "cancelled", PermissionDenied),
        ("doctor2", "confirmed", PermissionDenied),
        ("patient", "confirmed", PermissionDenied),
        ("doctor", "completed", ValidationError),
        ("doctor", "invalid", ValidationError),
    ],
)
def test_invalid_appointment_transitions(actors, chamber, future, actor, target, exception):
    appointment = svc.book_appointment(actors["patient"], chamber.pk, future)
    with pytest.raises(exception):
        svc.transition_appointment(actors[actor], appointment.pk, target)


def test_doctor_lifecycle_requires_elapsed_slot(actors, chamber, future):
    appointment = svc.book_appointment(actors["patient"], chamber.pk, future)
    svc.transition_appointment(actors["doctor"], appointment.pk, "confirmed")
    with pytest.raises(ValidationError):
        svc.transition_appointment(actors["doctor"], appointment.pk, "completed")
    m.Appointment.objects.filter(pk=appointment.pk).update(
        starts_at=timezone.now() - timedelta(minutes=30), ends_at=timezone.now() - timedelta(minutes=15)
    )
    completed = svc.transition_appointment(actors["doctor"], appointment.pk, "completed")
    assert completed.status == "completed"
    assert not m.Reservation.objects.filter(appointment=appointment).exists()
    with pytest.raises(ValidationError):
        svc.transition_appointment(actors["doctor"], appointment.pk, "confirmed")


def test_cancel_deadline(actors, chamber, future):
    appointment = svc.book_appointment(actors["patient"], chamber.pk, future)
    svc.transition_appointment(actors["doctor"], appointment.pk, "confirmed")
    m.Appointment.objects.filter(pk=appointment.pk).update(starts_at=timezone.now() + timedelta(minutes=30))
    with pytest.raises(ValidationError):
        svc.transition_appointment(actors["patient"], appointment.pk, "cancelled")


def test_diagnostic_price_snapshots_and_transitions(actors, diagnostic, future):
    booking = svc.book_diagnostic(actors["patient"], diagnostic.pk, future)
    diagnostic.price = 900
    diagnostic.save()
    booking.refresh_from_db()
    assert booking.price == 450
    svc.transition_diagnostic(actors["center"], booking.pk, "confirmed")
    m.DiagnosticBooking.objects.filter(pk=booking.pk).update(preferred_at=timezone.now())
    svc.transition_diagnostic(actors["center"], booking.pk, "checked_in")
    with pytest.raises(ValidationError):
        svc.transition_diagnostic(actors["center"], booking.pk, "in_service")
    svc.transition_diagnostic(actors["center"], booking.pk, "sample_collected")
    svc.transition_diagnostic(actors["center"], booking.pk, "in_service")
    completed = svc.transition_diagnostic(actors["center"], booking.pk, "completed")
    assert completed.status == "completed"


def test_diagnostic_no_sample_and_owner(actors, diagnostic, future):
    diagnostic.requires_sample = False
    diagnostic.save()
    booking = svc.book_diagnostic(actors["patient"], diagnostic.pk, future)
    with pytest.raises(PermissionDenied):
        svc.transition_diagnostic(actors["center2"], booking.pk, "confirmed")
    with pytest.raises(PermissionDenied):
        svc.transition_diagnostic(actors["patient"], booking.pk, "confirmed")
    svc.transition_diagnostic(actors["center"], booking.pk, "confirmed")
    m.DiagnosticBooking.objects.filter(pk=booking.pk).update(preferred_at=timezone.now())
    svc.transition_diagnostic(actors["center"], booking.pk, "checked_in")
    with pytest.raises(ValidationError):
        svc.transition_diagnostic(actors["center"], booking.pk, "sample_collected")
    svc.transition_diagnostic(actors["center"], booking.pk, "in_service")
    svc.transition_diagnostic(actors["center"], booking.pk, "completed")


def test_closed_exception_removes_slots(actors, chamber, future):
    assert svc.available_slots(chamber, future.date())
    m.ScheduleException.objects.create(chamber=chamber, date=future.date(), closed=True)
    assert svc.available_slots(chamber, future.date()) == []
