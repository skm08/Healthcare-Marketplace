from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import reverse
from unfold.admin import ModelAdmin
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

from apps.marketplace.services import audit

User = get_user_model()


def _account_status_action(request, queryset, active, *, admin_site):
    if request.POST.get("confirm_status_change") != "yes":
        return TemplateResponse(
            request,
            "admin/accounts/user/status_confirmation.html",
            {
                **admin_site.each_context(request),
                "title": "Confirm account status change",
                "opts": User._meta,
                "selected_ids": list(queryset.values_list("pk", flat=True)),
                "action_name": request.POST.get("action", ""),
                "action_index": request.POST.get("index", "0"),
                "action_label": "reactivate" if active else "suspend",
            },
        )
    changed = 0
    protected = 0
    for user_id in queryset.values_list("pk", flat=True).iterator():
        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=user_id)
            if user.pk == request.user.pk or user.is_superuser or user.is_staff:
                protected += 1
                continue
            if user.is_active != active:
                user.is_active = active
                user.save(update_fields=["is_active"])
                audit(request.user, "account.reactivate" if active else "account.suspend", user)
                changed += 1
    if changed:
        messages.success(request, f"Updated account status for {changed} account(s).")
    if protected:
        messages.warning(request, f"Skipped {protected} staff, superuser, or your own account.")
    return HttpResponseRedirect(reverse("admin:accounts_user_changelist"))


@admin.register(User)
class AccountAdmin(BaseUserAdmin, ModelAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm
    list_display = ("email", "full_name", "role", "account_status", "date_joined", "last_login")
    list_filter = ("role", "is_active", "date_joined")
    search_fields = ("email", "full_name", "phone")
    ordering = ("-date_joined",)
    list_per_page = 25
    view_on_site = False
    actions = ("suspend_selected", "reactivate_selected")

    fieldsets = (
        ("Account", {"fields": ("email", "password", "full_name", "role", "phone", "district", "address")}),
        (
            "Status and dates",
            {"fields": ("is_active", "email_verified", "phone_verified", "date_joined", "last_login")},
        ),
        ("Administrative access", {"fields": ("is_staff", "is_superuser", "groups", "user_permissions")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets

    @admin.display(description="Status", ordering="is_active")
    def account_status(self, obj):
        return "Active" if obj.is_active else "Suspended"

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if not request.user.is_superuser:
            queryset = queryset.filter(is_staff=False, is_superuser=False)
        return queryset.only(
            "id",
            "email",
            "full_name",
            "role",
            "is_active",
            "is_staff",
            "is_superuser",
            "date_joined",
            "last_login",
        )

    def has_module_permission(self, request):
        return request.user.is_superuser or request.user.has_perm("accounts.view_user")

    def has_view_permission(self, request, obj=None):
        if request.user.is_superuser:
            return True
        if not request.user.has_perm("accounts.view_user"):
            return False
        return obj is None or (not obj.is_staff and not obj.is_superuser)

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        if request.user.is_superuser:
            return True
        if not request.user.has_perm("accounts.manage_account_status"):
            return False
        # Operations Staff change account status only through the explicit confirmed action.
        return obj is None

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_password_permission(self, request, obj=None):
        return request.user.is_superuser

    def get_fieldsets(self, request, obj=None):
        if request.user.is_superuser:
            return self.fieldsets
        if obj is None:
            return ()
        return (
            (
                "Account details",
                {
                    "fields": (
                        "email",
                        "full_name",
                        "role",
                        "phone",
                        "district",
                        "address",
                        "date_joined",
                        "last_login",
                    )
                },
            ),
            ("Account status", {"fields": ("is_active", "email_verified", "phone_verified")}),
        )

    def get_readonly_fields(self, request, obj=None):
        if request.user.is_superuser:
            return ("email_verified", "phone_verified", "date_joined", "last_login")
        return tuple(
            field.name
            for field in self.model._meta.fields
            if field.name
            in {
                "email",
                "full_name",
                "role",
                "phone",
                "district",
                "address",
                "is_active",
                "email_verified",
                "phone_verified",
                "date_joined",
                "last_login",
            }
        )

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not request.user.is_superuser and not request.user.has_perm("accounts.manage_account_status"):
            return {}
        return actions

    @admin.action(description="Suspend selected marketplace accounts")
    def suspend_selected(self, request, queryset):
        return _account_status_action(request, queryset, False, admin_site=self.admin_site)

    @admin.action(description="Reactivate selected marketplace accounts")
    def reactivate_selected(self, request, queryset):
        return _account_status_action(request, queryset, True, admin_site=self.admin_site)

    def save_model(self, request, obj, form, change):
        if not request.user.is_superuser and change:
            raise PermissionDenied("Change account status through the confirmed admin action.")
        super().save_model(request, obj, form, change)


admin.site.unregister(Group)


@admin.register(Group)
class StaffGroupAdmin(BaseGroupAdmin, ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)
    view_on_site = False

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
