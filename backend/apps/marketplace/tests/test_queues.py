from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.marketplace import models as m
from apps.marketplace import services as svc

pytestmark = pytest.mark.django_db


def make_queue(actors, chamber):
    return m.ServiceQueue.objects.create(
        provider=chamber.provider,
        chamber=chamber,
        date=timezone.now().astimezone(svc.DHAKA).date(),
        key="test",
        baseline_minutes=15,
    )


def test_estimate_baseline_actual_durations_pause_stale(actors, chamber):
    queue = make_queue(actors, chamber)
    now = timezone.now()
    first = m.QueueEntry.objects.create(
        queue=queue, serial=1, status="in_service", started_at=now - timedelta(minutes=5)
    )
    m.QueueEntry.objects.create(queue=queue, serial=2)
    third = m.QueueEntry.objects.create(queue=queue, serial=3, patient=actors["patient"])
    assert svc.estimate_wait(queue, third, now)["estimated_minutes"] == 25
    assert svc.estimate_wait(queue, third, now)["ahead"] == 2
    m.QueueEntry.objects.create(
        queue=queue,
        serial=4,
        status="completed",
        started_at=now - timedelta(minutes=30),
        finished_at=now - timedelta(minutes=20),
    )
    assert svc.estimate_wait(queue, third, now)["estimated_minutes"] == 15
    queue.capacity = 2
    assert svc.estimate_wait(queue, third, now)["estimated_minutes"] == 5
    queue.paused = True
    assert svc.estimate_wait(queue, third, now)["estimated_minutes"] is None
    queue.paused = False
    assert svc.estimate_wait(queue, third, now + timedelta(hours=1))["estimated_minutes"] is None
    assert svc.estimate_wait(queue, first, now)["estimated_minutes"] == 0


def test_walkin_serial_and_queue_permissions(actors, chamber):
    day = timezone.now().astimezone(svc.DHAKA).date()
    queue = m.ServiceQueue.objects.create(
        provider=chamber.provider, chamber=chamber, date=day, key=f"{chamber.provider_id}:{chamber.pk}:{day}:"
    )
    entry = svc.check_in(actors["doctor"], queue=queue, walk_in_label="Walk-in A")
    second = svc.check_in(actors["doctor"], queue=queue, walk_in_label="Walk-in B")
    assert (entry.serial, second.serial) == (1, 2)
    with pytest.raises(PermissionDenied):
        svc.queue_change(actors["other"], queue.pk, entry.pk, "in_service")
    svc.queue_change(actors["doctor"], queue.pk, entry.pk, "in_service")
    with pytest.raises(ValidationError):
        svc.queue_change(actors["doctor"], queue.pk, second.pk, "in_service")
    svc.queue_change(actors["doctor"], queue.pk, entry.pk, "completed")
    svc.queue_change(actors["doctor"], queue.pk, second.pk, "skipped")
    svc.queue_change(actors["doctor"], queue.pk, second.pk, "waiting")
    svc.queue_change(actors["doctor"], queue.pk, second.pk, "no_show")
    with pytest.raises(ValidationError):
        svc.queue_change(actors["doctor"], queue.pk, second.pk, "waiting")


def test_check_in_only_service_date(actors, chamber, future):
    appointment = svc.book_appointment(actors["patient"], chamber.pk, future)
    svc.transition_appointment(actors["doctor"], appointment.pk, "confirmed")
    with pytest.raises(ValidationError):
        svc.check_in(actors["patient"], appointment=appointment)
    m.Appointment.objects.filter(pk=appointment.pk).update(starts_at=timezone.now() - timedelta(minutes=1))
    appointment.refresh_from_db()
    entry = svc.check_in(actors["patient"], appointment=appointment)
    assert svc.check_in(actors["patient"], appointment=appointment).pk == entry.pk
    assert entry.patient == actors["patient"]
    with pytest.raises(PermissionDenied):
        svc.check_in(actors["other"], appointment=appointment)


def test_provider_capacity_is_shared_across_chambers(actors, chamber):
    day = timezone.now().astimezone(svc.DHAKA).date()
    other_chamber = m.Chamber.objects.create(
        provider=chamber.provider,
        name="Second chamber",
        address="Dhaka",
        district="Dhaka",
        fee=500,
    )
    first_queue = m.ServiceQueue.objects.create(
        provider=chamber.provider, chamber=chamber, date=day, key="capacity-chamber-one", capacity=1
    )
    second_queue = m.ServiceQueue.objects.create(
        provider=chamber.provider, chamber=other_chamber, date=day, key="capacity-chamber-two", capacity=1
    )
    m.QueueEntry.objects.create(queue=first_queue, serial=1, status="in_service")
    waiting = m.QueueEntry.objects.create(queue=second_queue, serial=1)

    with pytest.raises(ValidationError, match="all service positions"):
        svc.queue_change(actors["doctor"], second_queue.pk, waiting.pk, "in_service")


def test_diagnostic_transition_check_in_always_creates_queue_entry(actors, diagnostic):
    now = timezone.now()
    booking = m.DiagnosticBooking.objects.create(
        patient=actors["patient"],
        test=diagnostic,
        preferred_at=now - timedelta(minutes=5),
        price=diagnostic.price,
        turnaround_hours=diagnostic.turnaround_hours,
        requires_sample=diagnostic.requires_sample,
        status="confirmed",
    )

    result = svc.transition_diagnostic(actors["patient"], booking.pk, "checked_in")

    assert result.status == "checked_in"
    entry = m.QueueEntry.objects.get(diagnostic_booking=booking)
    assert entry.queue.provider_id == diagnostic.provider_id
    assert entry.serial == 1
