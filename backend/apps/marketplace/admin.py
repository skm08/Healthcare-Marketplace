from django import forms
from django.contrib import admin
from django.db import transaction
from django.utils.html import format_html

from . import models as m
from .serializers import clean_image
from .services import audit


@admin.register(m.ProviderProfile)
class ProviderAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "specialty", "verification", "updated_at"]
    list_filter = ["verification", "user__role"]
    search_fields = ["user__email", "user__full_name", "bmdc"]
    readonly_fields = [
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
    ]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.has_perm("marketplace.verify_provider")

    def has_view_permission(self, request, obj=None):
        return request.user.has_perm("marketplace.verify_provider")

    def save_model(self, request, obj, form, change):
        with transaction.atomic():
            current = m.ProviderProfile.objects.select_for_update().get(pk=obj.pk)
            current.verification = obj.verification
            current.save(update_fields=["verification", "updated_at"])
            obj.verification = current.verification
            audit(request.user, "provider.verification." + current.verification, current)


@admin.register(m.Credential)
class CredentialAdmin(admin.ModelAdmin):
    list_display = ["id", "provider", "kind", "created_at"]
    fields = ["provider", "kind", "download", "created_at"]
    readonly_fields = fields

    @admin.display(description="Authorized download")
    def download(self, obj):
        return format_html('<a href="/api/v1/credentials/{}/download/">Download credential</a>', obj.pk)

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


@admin.register(m.Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ["id", "author", "status", "created_at"]
    list_filter = ["status"]
    readonly_fields = ["author", "text", "image", "created_at", "updated_at"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(m.Review)
class ReviewAdmin(PostAdmin):
    list_display = ["id", "rating", "status", "created_at"]
    readonly_fields = ["appointment", "rating", "text", "created_at", "updated_at"]


@admin.register(m.DiagnosticReview)
class DiagnosticReviewAdmin(PostAdmin):
    list_display = ["id", "rating", "status", "created_at"]
    list_filter = ["status"]
    readonly_fields = ["booking", "rating", "text", "created_at", "updated_at"]


@admin.register(m.Comment)
class CommentAdmin(PostAdmin):
    list_display = ["id", "author", "published", "created_at"]
    list_filter = ["published"]
    readonly_fields = ["post", "author", "text", "created_at", "updated_at"]


@admin.register(m.ContentReport)
class ReportAdmin(PostAdmin):
    list_display = ["id", "reporter", "resolved", "created_at"]
    list_filter = ["resolved"]
    readonly_fields = ["reporter", "post", "conversation", "reason", "created_at", "updated_at"]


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


@admin.register(m.Advertisement)
class AdvertisementAdmin(admin.ModelAdmin):
    form = AdvertisementForm
    list_display = ["title", "placement", "active", "starts_at", "ends_at"]
    list_filter = ["placement", "active"]


@admin.register(m.AuditEvent)
class AuditAdmin(admin.ModelAdmin):
    list_display = ["id", "actor", "action", "object_type", "object_id", "created_at"]
    readonly_fields = ["actor", "action", "object_type", "object_id", "created_at"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# Clinical contents and private messages intentionally have no admin registration.
