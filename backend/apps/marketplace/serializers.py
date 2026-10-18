import io
import warnings

from django.core.files.base import ContentFile
from django.db import transaction
from drf_spectacular.utils import extend_schema_field
from PIL import Image, UnidentifiedImageError
from rest_framework import serializers

from . import models as m
from .services import approved, audit, provider_for


def clean_image(value):
    if value.size > 5 * 1024 * 1024:
        raise serializers.ValidationError("Images must be no larger than 5 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(value)
            if image.format not in ["JPEG", "PNG", "WEBP"] or image.width * image.height > 16_000_000:
                raise serializers.ValidationError("Use a JPEG, PNG or WebP image below 16 megapixels.")
            image.load()
            image.thumbnail((1600, 1600))
            output = io.BytesIO()
            image.convert("RGB").save(output, format="JPEG", quality=85)
            return ContentFile(output.getvalue(), name="image.jpg")
    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombWarning,
        Image.DecompressionBombError,
        ValueError,
    ) as exc:
        raise serializers.ValidationError("Invalid image file.") from exc


class ProviderSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="user.full_name", read_only=True)
    role = serializers.CharField(source="user.role", read_only=True)
    average_rating = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()
    follower_count = serializers.IntegerField(source="followers.count", read_only=True)

    class Meta:
        model = m.ProviderProfile
        fields = [
            "id",
            "user",
            "name",
            "role",
            "verification",
            "title",
            "specialty",
            "bmdc",
            "biography",
            "qualifications",
            "languages",
            "district",
            "address",
            "phone",
            "avatar",
            "booking_horizon_days",
            "average_rating",
            "review_count",
            "follower_count",
        ]
        read_only_fields = ["id", "user", "verification"]

    def get_average_rating(self, obj) -> float | None:
        from django.db.models import Avg

        if obj.user.role == "center":
            return m.DiagnosticReview.objects.filter(
                booking__test__provider=obj, status="published"
            ).aggregate(value=Avg("rating"))["value"]
        return m.Review.objects.filter(appointment__provider=obj, status="published").aggregate(
            value=Avg("rating")
        )["value"]

    def get_review_count(self, obj) -> int:
        if obj.user.role == "center":
            return m.DiagnosticReview.objects.filter(booking__test__provider=obj, status="published").count()
        return m.Review.objects.filter(appointment__provider=obj, status="published").count()

    def validate_avatar(self, value):
        return clean_image(value)


class CredentialSerializer(serializers.ModelSerializer):
    file = serializers.FileField(write_only=True)

    class Meta:
        model = m.Credential
        fields = ["id", "provider", "kind", "file", "created_at"]
        read_only_fields = ["id", "provider", "created_at"]

    def validate_file(self, value):
        return clean_image(value)


class ExperienceSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.Experience
        fields = "__all__"
        read_only_fields = ["provider"]

    def validate(self, data):
        start = data.get("start_date", getattr(self.instance, "start_date", None))
        end = data.get("end_date", getattr(self.instance, "end_date", None))
        current = data.get("current", getattr(self.instance, "current", False))
        if end and (end < start or current):
            raise serializers.ValidationError(
                "End date must follow start date and be empty for current employment."
            )
        return data


class ChamberSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.Chamber
        fields = "__all__"
        read_only_fields = ["provider"]


class ScheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.Schedule
        fields = "__all__"

    def validate(self, data):
        chamber = data.get("chamber", getattr(self.instance, "chamber", None))
        provider = provider_for(self.context["request"].user, "doctor")
        if chamber.provider_id != provider.pk:
            raise serializers.ValidationError("Chamber ownership required.")
        start = data.get("start_time", getattr(self.instance, "start_time", None))
        end = data.get("end_time", getattr(self.instance, "end_time", None))
        weekday = data.get("weekday", getattr(self.instance, "weekday", None))
        if start >= end:
            raise serializers.ValidationError("Schedule end must follow start on the same day.")
        overlapping = m.Schedule.objects.filter(
            chamber__provider=provider, weekday=weekday, active=True, start_time__lt=end, end_time__gt=start
        )
        if self.instance:
            overlapping = overlapping.exclude(pk=self.instance.pk)
        if data.get("active", getattr(self.instance, "active", True)) and overlapping.exists():
            raise serializers.ValidationError("Doctor schedules may not overlap across chambers.")
        if data.get("active", getattr(self.instance, "active", True)):
            from django.utils import timezone

            from .services import DHAKA

            exceptions = m.ScheduleException.objects.filter(
                chamber__provider=provider,
                chamber__active=True,
                closed=False,
                date__gte=timezone.now().astimezone(DHAKA).date(),
            ).exclude(chamber=chamber)
            if any(
                e.date.weekday() == weekday and e.start_time < end and e.end_time > start for e in exceptions
            ):
                raise serializers.ValidationError("Schedule overlaps a dated commitment at another chamber.")
        return data


class ExceptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.ScheduleException
        fields = "__all__"

    def validate(self, data):
        chamber = data.get("chamber", getattr(self.instance, "chamber", None))
        provider = provider_for(self.context["request"].user, "doctor")
        if chamber.provider_id != provider.pk:
            raise serializers.ValidationError("Chamber ownership required.")
        closed = data.get("closed", getattr(self.instance, "closed", True))
        start = data.get("start_time", getattr(self.instance, "start_time", None))
        end = data.get("end_time", getattr(self.instance, "end_time", None))
        day = data.get("date", getattr(self.instance, "date", None))
        if not closed:
            if not start or not end or start >= end:
                raise serializers.ValidationError("Open exceptions require a valid start and end time.")
            from .services import schedule_windows

            for other in m.Chamber.objects.filter(provider=provider, active=True).exclude(pk=chamber.pk):
                if any(a < end and b > start for a, b in schedule_windows(other, day)):
                    raise serializers.ValidationError("Exception overlaps another chamber commitment.")
        return data


class AppointmentSerializer(serializers.ModelSerializer):
    provider_name = serializers.CharField(source="provider.user.full_name", read_only=True)
    chamber_name = serializers.CharField(source="chamber.name", read_only=True)
    patient_name = serializers.CharField(source="patient.full_name", read_only=True)

    class Meta:
        model = m.Appointment
        fields = "__all__"
        read_only_fields = ["patient", "provider", "ends_at", "fee", "status", "expires_at"]


class TestSerializer(serializers.ModelSerializer):
    provider_name = serializers.CharField(source="provider.user.full_name", read_only=True)

    class Meta:
        model = m.DiagnosticTest
        fields = "__all__"
        read_only_fields = ["provider"]


class DiagnosticBookingSerializer(serializers.ModelSerializer):
    test_name = serializers.CharField(source="test.name", read_only=True)
    provider = serializers.IntegerField(source="test.provider_id", read_only=True)
    provider_name = serializers.CharField(source="test.provider.user.full_name", read_only=True)
    patient_name = serializers.CharField(source="patient.full_name", read_only=True)
    has_review = serializers.SerializerMethodField()

    class Meta:
        model = m.DiagnosticBooking
        fields = "__all__"
        read_only_fields = ["patient", "price", "turnaround_hours", "requires_sample", "status"]

    def get_has_review(self, obj) -> bool:
        return hasattr(obj, "review")


class QueueEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = m.QueueEntry
        fields = [
            "id",
            "queue",
            "serial",
            "status",
            "appointment",
            "diagnostic_booking",
            "walk_in_label",
            "started_at",
            "finished_at",
            "updated_at",
        ]


class QueueSerializer(serializers.ModelSerializer):
    entries = serializers.SerializerMethodField()
    provider_name = serializers.CharField(source="provider.user.full_name", read_only=True)

    class Meta:
        model = m.ServiceQueue
        fields = [
            "id",
            "provider",
            "provider_name",
            "chamber",
            "date",
            "category",
            "capacity",
            "baseline_minutes",
            "paused",
            "updated_at",
            "entries",
        ]
        read_only_fields = ["provider", "paused"]

    @extend_schema_field(QueueEntrySerializer(many=True))
    def get_entries(self, obj):
        entries = obj.entries.all()
        if obj.provider.user_id != self.context["request"].user.pk:
            entries = entries.filter(patient=self.context["request"].user)
        return QueueEntrySerializer(entries, many=True).data

    def validate(self, data):
        provider = provider_for(self.context["request"].user)
        chamber = data.get("chamber")
        if provider.user.role == "doctor" and (not chamber or chamber.provider_id != provider.pk):
            raise serializers.ValidationError("Select your own chamber.")
        if provider.user.role == "center" and chamber:
            raise serializers.ValidationError("Diagnostic queues use categories, not doctor chambers.")
        if provider.user.role == "doctor" and data.get("capacity", 1) != 1:
            raise serializers.ValidationError("A doctor can serve only one consultation at a time.")
        return data


class ConversationSerializer(serializers.ModelSerializer):
    recipient = serializers.IntegerField(write_only=True)
    other_name = serializers.SerializerMethodField()
    other_role = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()

    class Meta:
        model = m.Conversation
        fields = [
            "id",
            "first",
            "second",
            "other_name",
            "other_role",
            "recipient",
            "unread_count",
            "updated_at",
        ]
        read_only_fields = ["first", "second"]

    def get_other_name(self, obj) -> str:
        return (obj.second if obj.first_id == self.context["request"].user.pk else obj.first).full_name

    def get_other_role(self, obj) -> str:
        return (obj.second if obj.first_id == self.context["request"].user.pk else obj.first).role

    def get_unread_count(self, obj) -> int:
        user = self.context["request"].user
        cursor = obj.first_read_message_id if obj.first_id == user.pk else obj.second_read_message_id
        qs = obj.messages.exclude(sender=user)
        return qs.filter(pk__gt=cursor).count()


class MessageSerializer(serializers.ModelSerializer):
    image = serializers.ImageField(required=False, write_only=True)
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = m.Message
        fields = ["id", "sender", "text", "image", "image_url", "created_at"]
        read_only_fields = ["sender"]

    def get_image_url(self, obj) -> str | None:
        return f"/api/v1/conversations/{obj.conversation_id}/image/?message={obj.pk}" if obj.image else None

    def validate_image(self, value):
        return clean_image(value)

    def validate(self, data):
        if not data.get("text", "").strip() and not data.get("image"):
            raise serializers.ValidationError("Enter a message or an image.")
        return data


CLINICAL_FIELDS = ["summary", "findings", "diagnosis", "treatment", "prescription_notes", "follow_up"]


class MedicalRecordSerializer(serializers.ModelSerializer):
    correction_reason = serializers.CharField(write_only=True, required=False, max_length=2000)
    doctor_name = serializers.CharField(source="appointment.provider.user.full_name", read_only=True)
    consultation_date = serializers.DateTimeField(source="appointment.starts_at", read_only=True)

    class Meta:
        model = m.MedicalRecord
        fields = [
            "id",
            "appointment",
            "doctor_name",
            "consultation_date",
            *CLINICAL_FIELDS,
            "created_at",
            "updated_at",
            "correction_reason",
        ]

    def validate(self, data):
        provider = provider_for(self.context["request"].user, "doctor")
        approved(provider)
        appointment = data.get("appointment", getattr(self.instance, "appointment", None))
        if appointment.provider_id != provider.pk or appointment.status != "completed":
            raise serializers.ValidationError("Only your completed consultations are eligible.")
        if self.instance and appointment.pk != self.instance.appointment_id:
            raise serializers.ValidationError("The consultation cannot be changed.")
        if self.instance and not data.get("correction_reason", "").strip():
            raise serializers.ValidationError({"correction_reason": "Provide a reason for correction."})
        return data

    @transaction.atomic
    def create(self, validated_data):
        user = self.context["request"].user
        provider = m.ProviderProfile.objects.select_for_update().select_related("user").get(user=user)
        approved(provider)
        appointment = m.Appointment.objects.select_for_update().get(pk=validated_data["appointment"].pk)
        if appointment.provider_id != provider.pk or appointment.status != "completed":
            raise serializers.ValidationError("Only your completed consultations are eligible.")
        validated_data.pop("correction_reason", None)
        validated_data["appointment"] = appointment
        obj = m.MedicalRecord.objects.create(**validated_data)
        audit(user, "record.create", obj)
        return obj

    @transaction.atomic
    def update(self, instance, validated_data):
        user = self.context["request"].user
        provider = m.ProviderProfile.objects.select_for_update().select_related("user").get(user=user)
        approved(provider)
        appointment = m.Appointment.objects.select_for_update().get(pk=instance.appointment_id)
        if appointment.provider_id != provider.pk or appointment.status != "completed":
            raise serializers.ValidationError("Only your completed consultations are eligible.")
        instance = m.MedicalRecord.objects.select_for_update().get(pk=instance.pk)
        reason = validated_data.pop("correction_reason")
        m.RecordRevision.objects.create(
            record=instance,
            actor=user,
            previous={field: getattr(instance, field) for field in CLINICAL_FIELDS},
            reason=reason,
        )
        obj = super().update(instance, validated_data)
        audit(user, "record.correct", obj)
        return obj


class PostSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.full_name", read_only=True)
    author_role = serializers.CharField(source="author.role", read_only=True)
    verified = serializers.SerializerMethodField()
    reaction_count = serializers.IntegerField(source="reactions.count", read_only=True)
    comment_count = serializers.SerializerMethodField()

    class Meta:
        model = m.Post
        fields = [
            "id",
            "author",
            "author_name",
            "author_role",
            "verified",
            "text",
            "image",
            "status",
            "reaction_count",
            "comment_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["author", "status"]

    def get_verified(self, obj) -> bool:
        return (
            obj.author.role == "doctor"
            and m.ProviderProfile.objects.filter(
                user=obj.author, verification="approved", user__is_active=True
            ).exists()
        )

    def get_comment_count(self, obj) -> int:
        return obj.comments.filter(published=True).count()

    def validate_image(self, value):
        return clean_image(value) if value else None

    def validate(self, data):
        if not data.get("text", getattr(self.instance, "text", "")).strip() and not data.get(
            "image", getattr(self.instance, "image", None)
        ):
            raise serializers.ValidationError("Enter text or upload an image.")
        return data


class CommentSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.full_name", read_only=True)

    class Meta:
        model = m.Comment
        fields = ["id", "author", "author_name", "text", "published", "created_at"]
        read_only_fields = ["author", "published"]


class ReviewSerializer(serializers.ModelSerializer):
    provider = serializers.IntegerField(source="appointment.provider_id", read_only=True)
    patient_name = serializers.SerializerMethodField()

    class Meta:
        model = m.Review
        fields = ["id", "appointment", "provider", "patient_name", "rating", "text", "status", "created_at"]
        read_only_fields = ["status"]

    def get_patient_name(self, obj) -> str:
        return "Verified consultation"

    def validate_appointment(self, value):
        user = self.context["request"].user
        if user.role != "patient" or value.patient_id != user.pk or value.status != "completed":
            raise serializers.ValidationError("Only your completed consultations are eligible.")
        return value


class DiagnosticReviewSerializer(serializers.ModelSerializer):
    center = serializers.IntegerField(source="booking.test.provider_id", read_only=True)
    center_name = serializers.CharField(source="booking.test.provider.user.full_name", read_only=True)
    patient_name = serializers.SerializerMethodField()
    status = serializers.CharField(read_only=True)

    class Meta:
        model = m.DiagnosticReview
        fields = [
            "id",
            "booking",
            "center",
            "center_name",
            "patient_name",
            "rating",
            "text",
            "status",
            "created_at",
        ]
        read_only_fields = ["status"]

    def get_patient_name(self, obj) -> str:
        return "Verified customer"

    def validate_booking(self, value):
        user = self.context["request"].user
        if user.role != "patient" or value.patient_id != user.pk or value.status != "completed":
            raise serializers.ValidationError("Only your completed diagnostic bookings are eligible.")
        return value


class AdvertisementSerializer(serializers.ModelSerializer):
    sponsored = serializers.SerializerMethodField()

    class Meta:
        model = m.Advertisement
        fields = ["id", "title", "image", "description", "destination_url", "placement", "sponsored"]

    def get_sponsored(self, obj) -> bool:
        return True
