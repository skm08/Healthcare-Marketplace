from datetime import timedelta

from django import forms
from django.conf import settings
from django.contrib import admin
from django.db import transaction
from django.db.models import Count, Max, Q
from django.utils import timezone
from django.utils.html import format_html
from unfold.admin import ModelAdmin, TabularInline

from . import models as m
from .serializers import clean_image
from .services import audit


def status_badge(value):
    palette = {
        "approved": ("#dcfce7", "#166534"),
        "published": ("#dcfce7", "#166534"),
        "completed": ("#dcfce7", "#166534"),
        "pending": ("#fef3c7", "#92400e"),
        "requested": ("#dbeafe", "#1e40af"),
        "confirmed": ("#dbeafe", "#1e40af"),
        "rejected": ("#fee2e2", "#991b1b"),
        "suspended": ("#fee2e2", "#991b1b"),
        "cancelled": ("#f1f5f9", "#475569"),
        "removed": ("#fee2e2", "#991b1b"),
    }
    background, foreground = palette.get(str(value).lower(), ("#e2e8f0", "#334155"))
    return format_html(
        '<span style="display:inline-block;padding:3px 9px;border-radius:999px;background:{};color:{};font-weight:650">{}</span>',
        background,
        foreground,
        str(value).replace("_", " ").title(),
    )


class ProviderVerificationForm(forms.ModelForm):
    confirm_verification_decision = forms.BooleanField(
        required=False,
        label="I confirm this verification decision",
        help_text="A confirmation is required before approving, rejecting, or suspending a provider.",
    )

    class Meta:
        model = m.ProviderProfile
        fields = ("verification",)

    def clean(self):
        cleaned = super().clean()
        next_status = cleaned.get("verification")
        if (
            self.instance.pk
            and next_status != self.instance.verification
            and not cleaned.get("confirm_verification_decision")
        ):
            self.add_error(
                "confirm_verification_decision", "Confirm the verification decision before saving."
            )
        return cleaned


class ExperienceInline(TabularInline):
    model = m.Experience
    extra = 0
    can_delete = False
    show_change_link = False
    fields = ("institution", "designation", "start_date", "end_date", "current", "description")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(m.ProviderProfile)
class ProviderAdmin(ModelAdmin):
    form = ProviderVerificationForm
    list_display = ("provider_name", "provider_role", "specialty", "verification_badge", "updated_at")
    list_filter = ("verification", "user__role", "user__is_active", "district")
    search_fields = ("user__email", "user__full_name", "bmdc", "specialty", "district")
    list_select_related = ("user",)
    list_per_page = 25
    ordering = ("verification", "-updated_at")
    fieldsets = (
        (
            "Identity and verification",
            {
                "fields": (
                    "user",
                    "verification",
                    "confirm_verification_decision",
                    "bmdc",
                    "created_at",
                    "updated_at",
                ),
                "classes": ("tab",),
            },
        ),
        (
            "Professional profile",
            {
                "fields": ("title", "specialty", "biography", "qualifications", "languages", "avatar"),
                "classes": ("tab",),
            },
        ),
        (
            "Contact and booking",
            {"fields": ("district", "address", "phone", "booking_horizon_days"), "classes": ("tab",)},
        ),
    )
    readonly_fields = (
        "user",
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
        "created_at",
        "updated_at",
    )
    inlines = (ExperienceInline,)

    @admin.display(description="Provider", ordering="user__full_name")
    def provider_name(self, obj):
        return obj.user.full_name or obj.user.email

    @admin.display(description="Account type", ordering="user__role")
    def provider_role(self, obj):
        return obj.user.get_role_display()

    @admin.display(description="Verification", ordering="verification")
    def verification_badge(self, obj):
        return status_badge(obj.verification)

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("user")
            .prefetch_related("credentials", "experiences")
        )

    def has_module_permission(self, request):
        return request.user.has_perm("marketplace.verify_provider")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.has_perm("marketplace.verify_provider")

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def save_model(self, request, obj, form, change):
        if not change:
            return
        with transaction.atomic():
            current = m.ProviderProfile.objects.select_for_update().get(pk=obj.pk)
            if current.verification != obj.verification:
                current.verification = obj.verification
                current.save(update_fields=["verification", "updated_at"])
                audit(request.user, "provider.verification." + current.verification, current)
            obj.verification = current.verification


@admin.register(m.Credential)
class CredentialAdmin(ModelAdmin):
    list_display = ("id", "provider_name", "kind", "created_at", "authorized_download")
    list_filter = ("kind", "created_at")
    search_fields = ("provider__user__full_name", "provider__user__email", "kind")
    list_select_related = ("provider__user",)
    fields = ("provider", "kind", "created_at", "authorized_download")
    readonly_fields = fields
    list_per_page = 25

    @admin.display(description="Provider", ordering="provider__user__full_name")
    def provider_name(self, obj):
        return obj.provider.user.full_name

    @admin.display(description="Secure document")
    def authorized_download(self, obj):
        return format_html('<a href="/api/v1/credentials/{}/download/">Open authorized document</a>', obj.pk)

    def has_module_permission(self, request):
        return request.user.has_perm("marketplace.verify_provider")

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class AuditedModerationAdmin(ModelAdmin):
    list_per_page = 25
    view_on_site = False
    audit_action = "content.moderation"
    moderation_field = "status"
    source_fields = ()

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return tuple(self.source_fields) + tuple(
            field.name
            for field in self.model._meta.fields
            if field.name not in set(self.source_fields) | {self.moderation_field, "updated_at"}
        )

    def save_model(self, request, obj, form, change):
        if not change:
            return
        with transaction.atomic():
            current = self.model.objects.select_for_update().get(pk=obj.pk)
            value = getattr(obj, self.moderation_field)
            if getattr(current, self.moderation_field) != value:
                setattr(current, self.moderation_field, value)
                current.save(update_fields=[self.moderation_field, "updated_at"])
                audit(request.user, self.audit_action + "." + str(value), current)
            setattr(obj, self.moderation_field, getattr(current, self.moderation_field))


@admin.register(m.Post)
class PostAdmin(AuditedModerationAdmin):
    list_display = ("id", "author_name", "author_role", "status_badge", "created_at")
    list_filter = ("status", "created_at", "author__role")
    search_fields = ("author__email", "author__full_name", "id")
    list_select_related = ("author",)
    source_fields = ("author", "text", "image", "created_at", "updated_at")

    @admin.display(description="Author", ordering="author__full_name")
    def author_name(self, obj):
        return obj.author.full_name

    @admin.display(description="Role", ordering="author__role")
    def author_role(self, obj):
        return obj.author.get_role_display()

    @admin.display(description="Publication", ordering="status")
    def status_badge(self, obj):
        return status_badge(obj.status)


@admin.register(m.Review)
class ReviewAdmin(AuditedModerationAdmin):
    list_display = ("id", "doctor_name", "rating", "status_badge", "created_at")
    list_filter = ("status", "rating", "created_at")
    search_fields = ("appointment__provider__user__full_name", "appointment__provider__user__email", "id")
    list_select_related = ("appointment__provider__user",)
    source_fields = ("appointment", "rating", "text", "created_at", "updated_at")

    @admin.display(description="Doctor", ordering="appointment__provider__user__full_name")
    def doctor_name(self, obj):
        return obj.appointment.provider.user.full_name

    @admin.display(description="Status", ordering="status")
    def status_badge(self, obj):
        return status_badge(obj.status)


@admin.register(m.DiagnosticReview)
class DiagnosticReviewAdmin(AuditedModerationAdmin):
    list_display = ("id", "center_name", "rating", "status_badge", "created_at")
    list_filter = ("status", "rating", "created_at")
    search_fields = ("booking__test__provider__user__full_name", "booking__test__name", "id")
    list_select_related = ("booking__test__provider__user",)
    source_fields = ("booking", "rating", "text", "created_at", "updated_at")

    @admin.display(description="Center", ordering="booking__test__provider__user__full_name")
    def center_name(self, obj):
        return obj.booking.test.provider.user.full_name

    @admin.display(description="Status", ordering="status")
    def status_badge(self, obj):
        return status_badge(obj.status)


@admin.register(m.Comment)
class CommentAdmin(AuditedModerationAdmin):
    moderation_field = "published"
    audit_action = "comment.moderation"
    list_display = ("id", "author_name", "post_id", "published", "created_at")
    list_filter = ("published", "created_at")
    search_fields = ("author__email", "author__full_name", "id")
    list_select_related = ("author", "post")
    source_fields = ("post", "author", "text", "created_at", "updated_at")

    @admin.display(description="Author", ordering="author__full_name")
    def author_name(self, obj):
        return obj.author.full_name


@admin.register(m.ContentReport)
class ReportAdmin(AuditedModerationAdmin):
    moderation_field = "resolved"
    audit_action = "report.resolution"
    list_display = ("id", "post_reference", "reporter_reference", "resolved", "created_at")
    list_filter = ("resolved", "created_at")
    list_select_related = ("post",)
    source_fields = ("reporter", "post", "conversation", "reason", "created_at", "updated_at")

    @admin.display(description="Public post")
    def post_reference(self, obj):
        return obj.post_id or "—"

    @admin.display(description="Reporter reference")
    def reporter_reference(self, obj):
        return obj.reporter_id

    def get_queryset(self, request):
        # Complaint text may itself disclose private health or communication details.
        # General moderators handle public-content reports only; message reports remain aggregate metadata.
        return super().get_queryset(request).filter(conversation__isnull=True).select_related("post")


class AdvertisementForm(forms.ModelForm):
    class Meta:
        model = m.Advertisement
        fields = "__all__"

    def clean_image(self):
        image = self.cleaned_data["image"]
        return clean_image(image) if hasattr(image, "content_type") else image

    def clean(self):
        data = super().clean()
        if data.get("starts_at") and data.get("ends_at") and data["ends_at"] <= data["starts_at"]:
            raise forms.ValidationError("End must follow start.")
        if data.get("destination_url") and not data["destination_url"].startswith(("https://", "http://")):
            raise forms.ValidationError("Only HTTP(S) advertisement links are supported.")
        return data


class CampaignStatusFilter(admin.SimpleListFilter):
    title = "campaign state"
    parameter_name = "campaign_state"

    def lookups(self, request, model_admin):
        return (
            ("active", "Active"),
            ("scheduled", "Scheduled"),
            ("expired", "Expired"),
            ("paused", "Paused"),
        )

    def queryset(self, request, queryset):
        now = timezone.now()
        if self.value() == "active":
            return queryset.filter(active=True, starts_at__lte=now, ends_at__gt=now)
        if self.value() == "scheduled":
            return queryset.filter(active=True, starts_at__gt=now)
        if self.value() == "expired":
            return queryset.filter(ends_at__lte=now)
        if self.value() == "paused":
            return queryset.filter(active=False, ends_at__gt=now)
        return queryset


@admin.register(m.Advertisement)
class AdvertisementAdmin(ModelAdmin):
    form = AdvertisementForm
    list_display = ("title", "placement", "active_badge", "starts_at", "ends_at")
    list_filter = ("placement", CampaignStatusFilter, "active", "starts_at", "ends_at")
    search_fields = ("title", "description")
    date_hierarchy = "starts_at"
    list_per_page = 25
    fieldsets = (
        ("Campaign", {"fields": ("title", "description", "image"), "classes": ("tab",)}),
        (
            "Placement and schedule",
            {"fields": ("placement", "starts_at", "ends_at", "active"), "classes": ("tab",)},
        ),
        ("Destination", {"fields": ("destination_url",), "classes": ("tab",)}),
    )
    readonly_fields = ("created_at", "updated_at")

    @admin.display(description="Campaign status")
    def active_badge(self, obj):
        now = timezone.now()
        label = (
            "Expired"
            if obj.ends_at <= now
            else "Scheduled"
            if obj.starts_at > now
            else "Active"
            if obj.active
            else "Paused"
        )
        return status_badge(label)

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        audit(request.user, "advertisement.save", obj)


@admin.register(m.Appointment)
class AppointmentAdmin(ModelAdmin):
    list_display = (
        "id",
        "patient_reference",
        "doctor_name",
        "chamber",
        "starts_at",
        "status_badge",
        "created_at",
    )
    list_filter = ("status", "starts_at", "provider__verification")
    search_fields = ("id", "provider__user__full_name", "chamber__name")
    list_select_related = ("provider__user", "chamber")
    date_hierarchy = "starts_at"
    ordering = ("-starts_at",)
    list_per_page = 25
    fields = (
        "id",
        "patient_reference",
        "doctor_name",
        "chamber",
        "starts_at",
        "ends_at",
        "fee",
        "status",
        "created_at",
        "updated_at",
    )
    readonly_fields = fields

    @admin.display(description="Patient reference", ordering="patient_id")
    def patient_reference(self, obj):
        return f"Patient #{obj.patient_id}"

    @admin.display(description="Doctor", ordering="provider__user__full_name")
    def doctor_name(self, obj):
        return obj.provider.user.full_name

    @admin.display(description="Status", ordering="status")
    def status_badge(self, obj):
        return status_badge(obj.status)

    def has_module_permission(self, request):
        return request.user.has_perm("marketplace.view_appointment")

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(m.DiagnosticBooking)
class DiagnosticBookingAdmin(ModelAdmin):
    list_display = ("id", "patient_reference", "center_name", "test_name", "preferred_at", "status_badge")
    list_filter = ("status", "preferred_at", "test__category")
    search_fields = ("id", "test__name", "test__provider__user__full_name")
    list_select_related = ("test__provider__user", "test")
    date_hierarchy = "preferred_at"
    ordering = ("-preferred_at",)
    list_per_page = 25
    fields = (
        "id",
        "patient_reference",
        "center_name",
        "test_name",
        "preferred_at",
        "price",
        "turnaround_hours",
        "status",
        "created_at",
        "updated_at",
    )
    readonly_fields = fields

    @admin.display(description="Patient reference", ordering="patient_id")
    def patient_reference(self, obj):
        return f"Patient #{obj.patient_id}"

    @admin.display(description="Diagnostic center", ordering="test__provider__user__full_name")
    def center_name(self, obj):
        return obj.test.provider.user.full_name

    @admin.display(description="Test", ordering="test__name")
    def test_name(self, obj):
        return obj.test.name

    @admin.display(description="Status", ordering="status")
    def status_badge(self, obj):
        return status_badge(obj.status)

    def has_module_permission(self, request):
        return request.user.has_perm("marketplace.view_diagnosticbooking")

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(m.DiagnosticTest)
class DiagnosticTestAdmin(ModelAdmin):
    list_display = ("name", "category", "center_name", "price", "available", "turnaround_hours")
    list_filter = ("category", "available", "requires_sample")
    search_fields = ("name", "category", "provider__user__full_name")
    list_select_related = ("provider__user",)
    list_per_page = 25
    fields = (
        "name",
        "category",
        "center_name",
        "description",
        "price",
        "turnaround_hours",
        "preparation",
        "available",
        "requires_sample",
        "created_at",
        "updated_at",
    )
    readonly_fields = fields

    @admin.display(description="Center", ordering="provider__user__full_name")
    def center_name(self, obj):
        return obj.provider.user.full_name

    def has_module_permission(self, request):
        return request.user.has_perm("marketplace.view_diagnostictest")

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class QueueKindFilter(admin.SimpleListFilter):
    title = "queue type"
    parameter_name = "queue_type"

    def lookups(self, request, model_admin):
        return (("doctor", "Doctor"), ("diagnostic", "Diagnostic"))

    def queryset(self, request, queryset):
        if self.value() == "doctor":
            return queryset.filter(chamber__isnull=False)
        if self.value() == "diagnostic":
            return queryset.filter(chamber__isnull=True)
        return queryset


@admin.register(m.ServiceQueue)
class ServiceQueueAdmin(ModelAdmin):
    list_display = (
        "key",
        "provider_name",
        "date",
        "pause_badge",
        "waiting_count",
        "serving_count",
        "last_update",
        "stale_badge",
    )
    list_filter = ("date", "paused", QueueKindFilter, "category")
    search_fields = ("key", "provider__user__full_name", "chamber__name", "category")
    list_select_related = ("provider__user", "chamber")
    ordering = ("-date", "key")
    list_per_page = 25
    fields = (
        "key",
        "provider",
        "chamber",
        "date",
        "category",
        "paused",
        "capacity",
        "baseline_minutes",
        "last_update",
        "waiting_count",
        "serving_count",
        "stale_badge",
    )
    readonly_fields = fields

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("provider__user", "chamber")
            .annotate(
                _waiting=Count("entries", filter=Q(entries__status__in=("waiting", "arrived"))),
                _serving=Count("entries", filter=Q(entries__status__in=("serving", "in_service"))),
                _last_update=Max("entries__updated_at"),
            )
        )

    @admin.display(description="Provider", ordering="provider__user__full_name")
    def provider_name(self, obj):
        return obj.provider.user.full_name

    @admin.display(description="Queue status", ordering="paused")
    def pause_badge(self, obj):
        return status_badge("paused" if obj.paused else "active")

    @admin.display(description="Waiting", ordering="_waiting")
    def waiting_count(self, obj):
        return obj._waiting

    @admin.display(description="In service", ordering="_serving")
    def serving_count(self, obj):
        return obj._serving

    @admin.display(description="Last activity", ordering="_last_update")
    def last_update(self, obj):
        return obj._last_update or "No entries"

    @admin.display(description="Data freshness", ordering="_last_update")
    def stale_badge(self, obj):
        last_update = obj._last_update
        stale = last_update is None or last_update < timezone.now() - timedelta(
            minutes=settings.QUEUE_FRESHNESS_MINUTES
        )
        return status_badge("stale · estimate unavailable" if stale else "recently updated")

    def has_module_permission(self, request):
        return request.user.has_perm("marketplace.view_servicequeue")

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(m.QueueEntry)
class QueueEntryAdmin(ModelAdmin):
    list_display = ("id", "queue", "serial", "status_badge", "patient_reference", "updated_at")
    list_filter = ("status", "queue__date")
    search_fields = ("queue__key", "serial", "id")
    list_select_related = ("queue",)
    ordering = ("-updated_at",)
    list_per_page = 25
    fields = (
        "queue",
        "serial",
        "status",
        "patient_reference",
        "appointment_id",
        "diagnostic_booking_id",
        "updated_at",
    )
    readonly_fields = fields

    @admin.display(description="Patient reference", ordering="patient_id")
    def patient_reference(self, obj):
        return f"Patient #{obj.patient_id}" if obj.patient_id else "Walk-in"

    @admin.display(description="Status", ordering="status")
    def status_badge(self, obj):
        return status_badge(obj.status)

    def has_module_permission(self, request):
        return request.user.has_perm("marketplace.view_queueentry")

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(m.Conversation)
class ConversationMetadataAdmin(ModelAdmin):
    list_display = ("id", "participant_references", "created_at", "last_activity", "reported")
    list_filter = ("created_at",)
    search_fields = ("id", "first_id", "second_id")
    list_per_page = 25
    ordering = ("-updated_at",)
    fields = ("id", "participant_references", "created_at", "last_activity", "reported")
    readonly_fields = fields

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .annotate(
                _last_activity=Max("messages__created_at"),
                _reported=Count("contentreport", filter=Q(contentreport__resolved=False)),
            )
        )

    @admin.display(description="Participants")
    def participant_references(self, obj):
        return f"Account #{obj.first_id} · Account #{obj.second_id}"

    @admin.display(description="Last activity", ordering="_last_activity")
    def last_activity(self, obj):
        return obj._last_activity or "No messages"

    @admin.display(description="Unresolved report", boolean=True, ordering="_reported")
    def reported(self, obj):
        return bool(obj._reported)

    def has_module_permission(self, request):
        return request.user.has_perm("marketplace.view_conversation")

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(m.AuditEvent)
class AuditAdmin(ModelAdmin):
    list_display = ("id", "actor_reference", "action", "object_type", "object_id", "created_at")
    list_filter = ("action", "object_type", "created_at")
    search_fields = ("action", "object_type", "object_id")
    list_select_related = ("actor",)
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    list_per_page = 50
    fields = ("actor_reference", "action", "object_type", "object_id", "created_at")
    readonly_fields = fields

    @admin.display(description="Staff account", ordering="actor_id")
    def actor_reference(self, obj):
        return f"Account #{obj.actor_id}" if obj.actor_id else "System"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(m.Reaction)
class ReactionAdmin(ModelAdmin):
    list_display = ("id", "post_id", "user_reference")
    list_filter = ("post__status", "post__created_at")
    search_fields = ("post__id", "user_id")
    fields = ("post_id", "user_reference")
    readonly_fields = fields
    list_per_page = 25

    @admin.display(description="Account reference")
    def user_reference(self, obj):
        return f"Account #{obj.user_id}"

    def has_module_permission(self, request):
        return request.user.has_perm("marketplace.view_reaction")

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(m.Follow)
class FollowAdmin(ModelAdmin):
    list_display = ("id", "provider_name", "user_reference")
    list_filter = ("provider__verification",)
    search_fields = ("provider__user__full_name", "user_id")
    list_select_related = ("provider__user",)
    fields = ("provider_name", "user_reference")
    readonly_fields = fields
    list_per_page = 25

    @admin.display(description="Followed doctor", ordering="provider__user__full_name")
    def provider_name(self, obj):
        return obj.provider.user.full_name

    @admin.display(description="Account reference")
    def user_reference(self, obj):
        return f"Account #{obj.user_id}"

    def has_module_permission(self, request):
        return request.user.has_perm("marketplace.view_follow")

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# Clinical contents and private message bodies intentionally have no admin registration.
