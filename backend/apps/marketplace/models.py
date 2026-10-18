import uuid
from pathlib import Path

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


def private_storage():
    return FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT)


def upload_path(instance, filename):
    return f"{instance._meta.model_name}/{uuid.uuid4().hex}{Path(filename).suffix.lower()}"


class Timestamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class ProviderProfile(Timestamped):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="provider_profile"
    )
    verification = models.CharField(
        max_length=12,
        default="pending",
        choices=[(x, x) for x in ["pending", "approved", "rejected", "suspended"]],
    )
    title = models.CharField(max_length=120, blank=True)
    specialty = models.CharField(max_length=120, blank=True, db_index=True)
    bmdc = models.CharField(max_length=80, blank=True)
    biography = models.TextField(blank=True)
    qualifications = models.TextField(blank=True)
    languages = models.CharField(max_length=200, blank=True)
    district = models.CharField(max_length=80, blank=True, db_index=True)
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    avatar = models.ImageField(upload_to=upload_path, blank=True)
    booking_horizon_days = models.PositiveSmallIntegerField(
        default=30, validators=[MinValueValidator(1), MaxValueValidator(180)]
    )

    def __str__(self):
        return self.user.full_name or self.user.email

    class Meta:
        permissions = [("verify_provider", "Can review provider identity and credentials")]


class Credential(Timestamped):
    provider = models.ForeignKey(ProviderProfile, on_delete=models.PROTECT, related_name="credentials")
    kind = models.CharField(max_length=100)
    file = models.FileField(upload_to=upload_path, storage=private_storage)


class Experience(Timestamped):
    provider = models.ForeignKey(ProviderProfile, on_delete=models.CASCADE, related_name="experiences")
    institution = models.CharField(max_length=200)
    designation = models.CharField(max_length=200)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    current = models.BooleanField(default=False)
    description = models.TextField(blank=True)


class Chamber(Timestamped):
    provider = models.ForeignKey(ProviderProfile, on_delete=models.PROTECT, related_name="chambers")
    name = models.CharField(max_length=200)
    address = models.TextField()
    district = models.CharField(max_length=80)
    phone = models.CharField(max_length=20, blank=True)
    fee = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    duration_minutes = models.PositiveSmallIntegerField(
        default=15, validators=[MinValueValidator(5), MaxValueValidator(180)]
    )
    active = models.BooleanField(default=True)


class Schedule(Timestamped):
    chamber = models.ForeignKey(Chamber, on_delete=models.CASCADE, related_name="schedules")
    weekday = models.PositiveSmallIntegerField(validators=[MaxValueValidator(6)])
    start_time = models.TimeField()
    end_time = models.TimeField()
    active = models.BooleanField(default=True)


class ScheduleException(Timestamped):
    chamber = models.ForeignKey(Chamber, on_delete=models.CASCADE, related_name="exceptions")
    date = models.DateField()
    closed = models.BooleanField(default=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["chamber", "date"], name="unique_chamber_exception")]


APPOINTMENT_STATUSES = ["requested", "confirmed", "rejected", "cancelled", "completed", "no_show"]


class Appointment(Timestamped):
    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="appointments"
    )
    provider = models.ForeignKey(ProviderProfile, on_delete=models.PROTECT, related_name="appointments")
    chamber = models.ForeignKey(Chamber, on_delete=models.PROTECT, related_name="appointments")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    status = models.CharField(
        max_length=20, default="requested", choices=[(x, x) for x in APPOINTMENT_STATUSES]
    )
    fee = models.DecimalField(max_digits=10, decimal_places=2)
    expires_at = models.DateTimeField()

    class Meta:
        indexes = [
            models.Index(fields=["provider", "starts_at", "ends_at"]),
            models.Index(fields=["status", "expires_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")), name="appointment_positive_duration"
            )
        ]


class Reservation(models.Model):
    appointment = models.OneToOneField(Appointment, on_delete=models.CASCADE, related_name="reservation")
    provider = models.ForeignKey(ProviderProfile, on_delete=models.PROTECT)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["provider", "starts_at"], name="one_active_provider_slot")
        ]


class DiagnosticTest(Timestamped):
    provider = models.ForeignKey(ProviderProfile, on_delete=models.PROTECT, related_name="tests")
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    turnaround_hours = models.PositiveIntegerField(default=24, validators=[MinValueValidator(1)])
    preparation = models.TextField(blank=True)
    available = models.BooleanField(default=True)
    requires_sample = models.BooleanField(default=False)


class DiagnosticBooking(Timestamped):
    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="diagnostic_bookings"
    )
    test = models.ForeignKey(DiagnosticTest, on_delete=models.PROTECT, related_name="bookings")
    preferred_at = models.DateTimeField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    turnaround_hours = models.PositiveIntegerField()
    requires_sample = models.BooleanField(default=False)
    status = models.CharField(
        max_length=20,
        default="requested",
        choices=[
            (x, x)
            for x in [
                "requested",
                "confirmed",
                "rejected",
                "cancelled",
                "checked_in",
                "sample_collected",
                "in_service",
                "completed",
                "no_show",
            ]
        ],
    )


class ServiceQueue(Timestamped):
    provider = models.ForeignKey(ProviderProfile, on_delete=models.PROTECT, related_name="queues")
    chamber = models.ForeignKey(Chamber, null=True, blank=True, on_delete=models.PROTECT)
    date = models.DateField()
    category = models.CharField(max_length=100, blank=True)
    key = models.CharField(max_length=200, unique=True)
    capacity = models.PositiveSmallIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(20)]
    )
    baseline_minutes = models.PositiveSmallIntegerField(
        default=15, validators=[MinValueValidator(1), MaxValueValidator(180)]
    )
    paused = models.BooleanField(default=False)
    next_serial = models.PositiveIntegerField(default=1)


class QueueEntry(Timestamped):
    queue = models.ForeignKey(ServiceQueue, on_delete=models.PROTECT, related_name="entries")
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    appointment = models.OneToOneField(Appointment, null=True, blank=True, on_delete=models.PROTECT)
    diagnostic_booking = models.OneToOneField(
        DiagnosticBooking, null=True, blank=True, on_delete=models.PROTECT
    )
    walk_in_label = models.CharField(max_length=50, blank=True)
    serial = models.PositiveIntegerField()
    status = models.CharField(max_length=20, default="waiting")
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["queue", "serial"], name="unique_queue_serial")]
        ordering = ["serial"]


class Conversation(Timestamped):
    first = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="conversations_first"
    )
    second = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="conversations_second"
    )
    first_read_at = models.DateTimeField(null=True, blank=True)
    second_read_at = models.DateTimeField(null=True, blank=True)
    first_read_message_id = models.PositiveBigIntegerField(default=0)
    second_read_message_id = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["first", "second"], name="unique_conversation_pair"),
            models.CheckConstraint(
                condition=models.Q(first__lt=models.F("second")), name="ordered_conversation_pair"
            ),
        ]


class Message(Timestamped):
    conversation = models.ForeignKey(Conversation, on_delete=models.PROTECT, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    text = models.TextField(blank=True, max_length=4000)
    image = models.ImageField(upload_to=upload_path, storage=private_storage, blank=True)


class MedicalRecord(Timestamped):
    appointment = models.OneToOneField(Appointment, on_delete=models.PROTECT, related_name="medical_record")
    summary = models.TextField()
    findings = models.TextField(blank=True)
    diagnosis = models.TextField(blank=True)
    treatment = models.TextField(blank=True)
    prescription_notes = models.TextField(blank=True)
    follow_up = models.TextField(blank=True)


class RecordRevision(models.Model):
    record = models.ForeignKey(MedicalRecord, on_delete=models.PROTECT, related_name="revisions")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    previous = models.JSONField()
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class AuditEvent(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=100)
    object_type = models.CharField(max_length=80)
    object_id = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)


class Post(Timestamped):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="posts")
    text = models.TextField(blank=True, max_length=5000)
    image = models.ImageField(upload_to=upload_path, blank=True)
    status = models.CharField(
        max_length=12,
        default="pending",
        choices=[(x, x) for x in ["pending", "published", "rejected", "removed"]],
    )


class Reaction(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="reactions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["post", "user"], name="unique_post_reaction")]


class Comment(Timestamped):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    text = models.TextField(max_length=1000)
    published = models.BooleanField(default=False)


class Follow(models.Model):
    provider = models.ForeignKey(ProviderProfile, on_delete=models.CASCADE, related_name="followers")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["provider", "user"], name="unique_provider_follow")]


class Review(Timestamped):
    appointment = models.OneToOneField(Appointment, on_delete=models.PROTECT, related_name="review")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    text = models.TextField(blank=True, max_length=2000)
    status = models.CharField(
        max_length=12, default="pending", choices=[(x, x) for x in ["pending", "published", "rejected"]]
    )


class DiagnosticReview(Timestamped):
    """Patient feedback tied to a completed diagnostic booking, never an unverified visit."""

    booking = models.OneToOneField(DiagnosticBooking, on_delete=models.PROTECT, related_name="review")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    text = models.TextField(blank=True, max_length=2000)
    status = models.CharField(
        max_length=12, default="pending", choices=[(x, x) for x in ["pending", "published", "rejected"]]
    )


class ContentReport(Timestamped):
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    post = models.ForeignKey(Post, null=True, blank=True, on_delete=models.PROTECT)
    conversation = models.ForeignKey(Conversation, null=True, blank=True, on_delete=models.PROTECT)
    reason = models.TextField(max_length=2000)
    resolved = models.BooleanField(default=False)


class Advertisement(Timestamped):
    title = models.CharField(max_length=200)
    image = models.ImageField(upload_to=upload_path)
    description = models.TextField(blank=True)
    destination_url = models.URLField(blank=True)
    placement = models.CharField(
        max_length=20, choices=[(x, x) for x in ["homepage", "doctors", "centers", "feed"]]
    )
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")), name="advertisement_date_range"
            )
        ]
