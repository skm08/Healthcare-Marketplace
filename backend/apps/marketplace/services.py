import math
import random
import time
from datetime import datetime, timedelta
from functools import wraps
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import OperationalError, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import (
    Appointment,
    AuditEvent,
    Chamber,
    DiagnosticBooking,
    DiagnosticTest,
    ProviderProfile,
    QueueEntry,
    Reservation,
    ServiceQueue,
)

DHAKA = ZoneInfo("Asia/Dhaka")
ACTIVE = ["requested", "confirmed"]


def retry_deadlock(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        for attempt in range(3):
            try:
                return fn(*args, **kwargs)
            except OperationalError as exc:
                if not exc.args or exc.args[0] not in (1205, 1213) or attempt == 2:
                    raise
                time.sleep(0.03 * (attempt + 1) + random.random() * 0.03)

    return wrapped


def audit(user, action, obj):
    AuditEvent.objects.create(actor=user, action=action, object_type=obj._meta.model_name, object_id=obj.pk)


def provider_for(user, role=None):
    if (
        not user.is_authenticated
        or not user.is_active
        or user.role not in ["doctor", "center"]
        or (role and user.role != role)
    ):
        raise PermissionDenied("This operation requires the appropriate provider account.")
    return ProviderProfile.objects.get_or_create(
        user=user, defaults={"district": user.district, "address": user.address, "phone": user.phone}
    )[0]


def approved(provider):
    if provider.verification != "approved" or not provider.user.is_active:
        raise ValidationError("This provider is not approved and active.")


def require_patient(user):
    if not user.is_authenticated or not user.is_active or user.role != "patient":
        raise PermissionDenied("A patient account is required.")


def expire_provider(provider, now):
    expired = Appointment.objects.filter(provider=provider, status="requested", expires_at__lte=now)
    QueueEntry.objects.filter(appointment__in=expired).update(status="cancelled", updated_at=now)
    Reservation.objects.filter(appointment__in=expired).delete()
    expired.update(status="cancelled", updated_at=now)


def sync_terminal_queue_entry(*, appointment=None, booking=None, status, now):
    queue_status = {
        "rejected": "cancelled",
        "cancelled": "cancelled",
        "completed": "completed",
        "no_show": "no_show",
    }.get(status)
    if queue_status:
        entries = (
            QueueEntry.objects.filter(appointment=appointment)
            if appointment
            else QueueEntry.objects.filter(diagnostic_booking=booking)
        )
        entries.update(status=queue_status, finished_at=now, updated_at=now)


def schedule_windows(chamber, day):
    exception = chamber.exceptions.filter(date=day).first()
    if exception:
        return [] if exception.closed else [(exception.start_time, exception.end_time)]
    return list(
        chamber.schedules.filter(weekday=day.weekday(), active=True).values_list("start_time", "end_time")
    )


def available_slots(chamber, day, now=None):
    now = now or timezone.now()
    approved(chamber.provider)
    if (
        not chamber.active
        or day < now.astimezone(DHAKA).date()
        or day > now.astimezone(DHAKA).date() + timedelta(days=chamber.provider.booking_horizon_days)
    ):
        return []
    reservations = list(
        Reservation.objects.filter(
            provider=chamber.provider,
            starts_at__lt=datetime.combine(day + timedelta(days=1), datetime.min.time(), DHAKA),
            ends_at__gt=datetime.combine(day, datetime.min.time(), DHAKA),
        ).exclude(appointment__status="requested", appointment__expires_at__lte=now)
    )
    result = []
    for start, end in schedule_windows(chamber, day):
        cursor = datetime.combine(day, start, DHAKA)
        finish = datetime.combine(day, end, DHAKA)
        while cursor + timedelta(minutes=chamber.duration_minutes) <= finish:
            slot_end = cursor + timedelta(minutes=chamber.duration_minutes)
            if cursor > now and not any(r.starts_at < slot_end and r.ends_at > cursor for r in reservations):
                result.append({"starts_at": cursor, "ends_at": slot_end})
            cursor = slot_end
    return result


@retry_deadlock
@transaction.atomic
def book_appointment(user, chamber_id, starts_at):
    require_patient(user)
    chamber = Chamber.objects.select_related("provider__user").get(pk=chamber_id)
    provider = ProviderProfile.objects.select_for_update().select_related("user").get(pk=chamber.provider_id)
    chamber = Chamber.objects.select_related("provider__user").get(pk=chamber_id)
    approved(provider)
    now = timezone.now()
    expire_provider(provider, now)
    slots = available_slots(chamber, starts_at.astimezone(DHAKA).date(), now)
    slot = next((s for s in slots if s["starts_at"] == starts_at), None)
    if slot is None:
        raise ValidationError({"starts_at": "This slot is unavailable."})
    if Reservation.objects.filter(
        provider=provider, starts_at__lt=slot["ends_at"], ends_at__gt=starts_at
    ).exists():
        raise ValidationError("This slot has already been reserved.")
    expiry = min(starts_at, now + timedelta(hours=getattr(settings, "PENDING_EXPIRY_HOURS", 24)))
    appointment = Appointment.objects.create(
        patient=user,
        provider=provider,
        chamber=chamber,
        starts_at=starts_at,
        ends_at=slot["ends_at"],
        fee=chamber.fee,
        expires_at=expiry,
    )
    Reservation.objects.create(
        appointment=appointment, provider=provider, starts_at=starts_at, ends_at=slot["ends_at"]
    )
    return appointment


APPOINTMENT_TRANSITIONS = {
    "requested": {"confirmed", "rejected", "cancelled"},
    "confirmed": {"cancelled", "completed", "no_show"},
}


@retry_deadlock
@transaction.atomic
def transition_appointment(user, pk, status):
    stub = Appointment.objects.get(pk=pk)
    ProviderProfile.objects.select_for_update().get(pk=stub.provider_id)
    obj = Appointment.objects.select_for_update().select_related("provider__user").get(pk=pk)
    owner = obj.provider.user_id == user.pk and user.role == "doctor"
    patient = obj.patient_id == user.pk and user.role == "patient"
    if not owner and not patient:
        raise PermissionDenied()
    if patient and status != "cancelled":
        raise PermissionDenied("Patients may only cancel appointments.")
    now = timezone.now()
    if obj.status == "requested" and obj.expires_at <= now:
        raise ValidationError("This request has expired.")
    if status not in APPOINTMENT_TRANSITIONS.get(obj.status, set()):
        raise ValidationError("Invalid appointment state transition.")
    if status == "confirmed":
        approved(obj.provider)
    if patient and obj.starts_at <= now + timedelta(hours=getattr(settings, "CANCELLATION_NOTICE_HOURS", 2)):
        raise ValidationError("The cancellation deadline has passed.")
    if status in ["completed", "no_show"] and obj.starts_at > now:
        raise ValidationError("A future consultation cannot be completed or marked absent.")
    obj.status = status
    obj.save(update_fields=["status", "updated_at"])
    sync_terminal_queue_entry(appointment=obj, status=status, now=now)
    if status not in ACTIVE:
        Reservation.objects.filter(appointment=obj).delete()
    audit(user, "appointment." + status, obj)
    return obj


@transaction.atomic
def book_diagnostic(user, test_id, preferred_at):
    require_patient(user)
    test = DiagnosticTest.objects.select_for_update().select_related("provider__user").get(pk=test_id)
    approved(test.provider)
    if (
        not test.available
        or preferred_at <= timezone.now()
        or preferred_at > timezone.now() + timedelta(days=test.provider.booking_horizon_days)
    ):
        raise ValidationError("Choose an available test and a future date within the booking horizon.")
    if (
        DiagnosticBooking.objects.filter(patient=user, test=test, preferred_at=preferred_at)
        .exclude(status__in=["rejected", "cancelled", "no_show"])
        .exists()
    ):
        raise ValidationError("You already have this booking.")
    return DiagnosticBooking.objects.create(
        patient=user,
        test=test,
        preferred_at=preferred_at,
        price=test.price,
        turnaround_hours=test.turnaround_hours,
        requires_sample=test.requires_sample,
    )


DIAGNOSTIC_TRANSITIONS = {
    "requested": {"confirmed", "rejected", "cancelled"},
    "confirmed": {"checked_in", "cancelled", "no_show"},
    "checked_in": {"sample_collected", "in_service", "no_show"},
    "sample_collected": {"in_service"},
    "in_service": {"completed"},
}


@transaction.atomic
def transition_diagnostic(user, pk, status):
    # Check-in always allocates the serial and queue row through the same
    # concurrency-safe path, whether invoked through the booking or queue API.
    if status == "checked_in":
        booking = DiagnosticBooking.objects.select_related("test__provider__user").get(pk=pk)
        check_in(user, booking=booking)
        return DiagnosticBooking.objects.select_related("test__provider__user").get(pk=pk)
    obj = DiagnosticBooking.objects.select_for_update().select_related("test__provider__user").get(pk=pk)
    owner = obj.test.provider.user_id == user.pk and user.role == "center"
    patient = obj.patient_id == user.pk and user.role == "patient"
    if not owner and not patient:
        raise PermissionDenied()
    if patient and status != "cancelled":
        raise PermissionDenied()
    if status not in DIAGNOSTIC_TRANSITIONS.get(obj.status, set()):
        raise ValidationError("Invalid diagnostic booking state transition.")
    if status == "confirmed":
        approved(obj.test.provider)
    if patient and obj.preferred_at <= timezone.now() + timedelta(
        hours=getattr(settings, "CANCELLATION_NOTICE_HOURS", 2)
    ):
        raise ValidationError("The cancellation deadline has passed.")
    if status == "sample_collected" and not obj.requires_sample:
        raise ValidationError("This service does not require sample collection.")
    if status == "no_show" and obj.preferred_at > timezone.now():
        raise ValidationError("A future diagnostic booking cannot be marked absent.")
    if status == "in_service" and obj.requires_sample and obj.status != "sample_collected":
        raise ValidationError("Record sample collection first.")
    if (
        status in ["checked_in", "sample_collected", "in_service", "completed"]
        and obj.preferred_at.astimezone(DHAKA).date() > timezone.now().astimezone(DHAKA).date()
    ):
        raise ValidationError("Service cannot begin before the booking date.")
    obj.status = status
    obj.save(update_fields=["status", "updated_at"])
    sync_terminal_queue_entry(booking=obj, status=status, now=timezone.now())
    audit(user, "diagnostic." + status, obj)
    return obj


@retry_deadlock
@transaction.atomic
def check_in(user, appointment=None, booking=None, queue=None, walk_in_label=""):
    if appointment:
        provider = appointment.provider
        chamber = appointment.chamber
        date = appointment.starts_at.astimezone(DHAKA).date()
        category = ""
    elif booking:
        provider = booking.test.provider
        chamber = None
        date = booking.preferred_at.astimezone(DHAKA).date()
        category = booking.test.category
    elif queue:
        provider, chamber, date, category = queue.provider, queue.chamber, queue.date, queue.category
    else:
        raise ValidationError("An appointment, booking or provider walk-in queue is required.")
    ProviderProfile.objects.select_for_update().get(pk=provider.pk)
    owner = provider.user_id == user.pk
    if not owner and not (
        (appointment and appointment.patient_id == user.pk) or (booking and booking.patient_id == user.pk)
    ):
        raise PermissionDenied()
    if date != timezone.now().astimezone(DHAKA).date():
        raise ValidationError("Check-in is available on the service date only.")
    if appointment:
        appointment = Appointment.objects.select_for_update().get(pk=appointment.pk)
        if appointment.status != "confirmed":
            raise ValidationError("Only confirmed appointments may check in.")
        existing = QueueEntry.objects.filter(appointment=appointment).first()
    elif booking:
        booking = DiagnosticBooking.objects.select_for_update().get(pk=booking.pk)
        if booking.status not in ["confirmed", "checked_in"]:
            raise ValidationError("Only confirmed bookings may check in.")
        existing = QueueEntry.objects.filter(diagnostic_booking=booking).first()
    else:
        existing = None
        if not owner or not walk_in_label:
            raise PermissionDenied("A provider-entered walk-in label is required.")
    if existing:
        return existing
    key = f"{provider.pk}:{chamber.pk if chamber else 0}:{date}:{category}"
    actual_queue, _ = ServiceQueue.objects.get_or_create(
        key=key,
        defaults={
            "provider": provider,
            "chamber": chamber,
            "date": date,
            "category": category,
            "baseline_minutes": chamber.duration_minutes if chamber else 15,
        },
    )
    if queue and queue.pk != actual_queue.pk:
        raise ValidationError("Booking does not belong to this queue.")
    actual_queue = ServiceQueue.objects.select_for_update().get(pk=actual_queue.pk)
    entry = QueueEntry.objects.create(
        queue=actual_queue,
        patient_id=appointment.patient_id if appointment else booking.patient_id if booking else None,
        appointment=appointment,
        diagnostic_booking=booking,
        walk_in_label=walk_in_label,
        serial=actual_queue.next_serial,
    )
    actual_queue.next_serial += 1
    actual_queue.save(update_fields=["next_serial", "updated_at"])
    if booking:
        booking.status = "checked_in"
        booking.save(update_fields=["status", "updated_at"])
    return entry


@retry_deadlock
@transaction.atomic
def queue_change(user, queue_id, entry_id, status):
    stub = ServiceQueue.objects.get(pk=queue_id)
    ProviderProfile.objects.select_for_update().get(pk=stub.provider_id)
    queue = ServiceQueue.objects.select_for_update().select_related("provider").get(pk=queue_id)
    if queue.provider.user_id != user.pk:
        raise PermissionDenied()
    entry = QueueEntry.objects.select_for_update().get(pk=entry_id, queue=queue)
    transitions = {
        "waiting": {"in_service", "skipped", "no_show"},
        "skipped": {"waiting", "no_show"},
        "in_service": {"completed"},
    }
    if status not in transitions.get(entry.status, set()):
        raise ValidationError("Invalid queue state transition.")
    now = timezone.now()
    if status == "in_service":
        active_services = QueueEntry.objects.filter(
            queue__provider=queue.provider,
            queue__date=queue.date,
            status="in_service",
        )
        if queue.chamber_id:
            active_services = active_services.filter(queue__chamber__isnull=False)
        if queue.paused or active_services.count() >= queue.capacity:
            raise ValidationError("Queue is paused or all service positions are occupied.")
        if entry.diagnostic_booking_id:
            transition_diagnostic(user, entry.diagnostic_booking_id, "in_service")
        if entry.appointment_id and (
            entry.appointment.status != "confirmed" or entry.appointment.starts_at > now
        ):
            raise ValidationError("The consultation is not ready to begin.")
        entry.started_at = now
    if status == "completed":
        if entry.appointment_id:
            transition_appointment(user, entry.appointment_id, "completed")
        if entry.diagnostic_booking_id:
            transition_diagnostic(user, entry.diagnostic_booking_id, "completed")
        entry.finished_at = now
    if status == "no_show":
        if entry.appointment_id:
            transition_appointment(user, entry.appointment_id, "no_show")
        if entry.diagnostic_booking_id:
            transition_diagnostic(user, entry.diagnostic_booking_id, "no_show")
    entry.status = status
    entry.save()
    queue.save(update_fields=["updated_at"])
    return entry


def estimate_wait(queue, entry, now=None):
    now = now or timezone.now()
    waiting = queue.entries.filter(status="waiting", serial__lt=entry.serial).count()
    serving = list(queue.entries.filter(status="in_service"))
    data = {
        "serial": entry.serial,
        "current_serving": [e.serial for e in serving],
        "ahead": waiting + len(serving),
        "estimated_minutes": None,
        "status": entry.status,
        "paused": queue.paused,
        "updated_at": queue.updated_at,
        "label": "Estimated waiting time",
        "unavailable_reason": None,
    }
    if queue.paused:
        data["unavailable_reason"] = "Queue is paused."
        return data
    if (
        queue.date != now.astimezone(DHAKA).date()
        or (now - queue.updated_at).total_seconds() > getattr(settings, "QUEUE_FRESHNESS_MINUTES", 30) * 60
    ):
        data["unavailable_reason"] = "Queue updates are stale; ask the provider for an update."
        return data
    if entry.status != "waiting":
        data["estimated_minutes"] = 0 if entry.status == "in_service" else None
        return data
    durations = [
        (e.finished_at - e.started_at).total_seconds() / 60
        for e in queue.entries.filter(
            status="completed", started_at__isnull=False, finished_at__isnull=False
        ).order_by("-finished_at")[:20]
    ]
    baseline = max(1, sum(durations) / len(durations)) if durations else queue.baseline_minutes
    lanes = [
        max(0, baseline - (now - e.started_at).total_seconds() / 60) if e.started_at else baseline
        for e in serving
    ]
    lanes += [0] * max(0, queue.capacity - len(lanes))
    for _ in range(waiting):
        index = lanes.index(min(lanes))
        lanes[index] += baseline
    data["estimated_minutes"] = math.ceil(min(lanes))
    return data


def participant_filter(user):
    return Q(first=user) | Q(second=user)
