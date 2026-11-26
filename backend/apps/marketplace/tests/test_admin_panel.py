from datetime import timedelta

import pytest
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import Client

from apps.core.admin_dashboard import dashboard_callback
from apps.marketplace import models as m
from apps.marketplace.admin import AdvertisementForm, ProviderVerificationForm

pytestmark = pytest.mark.django_db
User = get_user_model()


def make_staff(email="staff@example.test", permissions=()):
    user = User.objects.create_user(
        email=email, password="Strong!Pass2026", full_name="Staff User", is_staff=True
    )
    for label in permissions:
        app_label, codename = label.split(".")
        user.user_permissions.add(
            Permission.objects.get(content_type__app_label=app_label, codename=codename)
        )
    return user


def test_non_staff_cannot_access_admin(actors):
    client = Client()
    client.force_login(actors["patient"])
    response = client.get("/admin/")
    assert response.status_code == 302
    assert "/admin/login/" in response["Location"]


def test_staff_dashboard_and_sidebar_are_permission_aware():
    staff = make_staff()
    client = Client()
    client.force_login(staff)
    response = client.get("/admin/")
    assert response.status_code == 200
    assert b"Operations overview" in response.content
    assert b"Patients" not in response.content


def test_verification_staff_can_review_provider_but_cannot_edit_credentials(actors):
    staff = make_staff(permissions=("marketplace.verify_provider",))
    client = Client()
    client.force_login(staff)
    response = client.get("/admin/marketplace/providerprofile/")
    assert response.status_code == 200
    provider = actors["doctor"].provider_profile
    detail = client.get(f"/admin/marketplace/providerprofile/{provider.pk}/change/")
    assert detail.status_code == 200
    assert b"I confirm this verification decision" in detail.content

    credential_admin = admin.site._registry[m.Credential]
    request = type("Request", (), {"user": staff})()
    assert credential_admin.has_view_permission(request)
    assert not credential_admin.has_change_permission(request)


def test_verification_decision_is_authorized_and_audited(actors):
    staff = make_staff(permissions=("marketplace.verify_provider",))
    provider = actors["doctor"].provider_profile
    provider.verification = "pending"
    provider.save(update_fields=["verification"])
    provider.verification = "approved"
    provider_admin = admin.site._registry[m.ProviderProfile]
    request = type("Request", (), {"user": staff})()
    provider_admin.save_model(request, provider, form=None, change=True)

    provider.refresh_from_db()
    assert provider.verification == "approved"
    assert m.AuditEvent.objects.filter(
        actor=staff,
        action="provider.verification.approved",
        object_type="providerprofile",
        object_id=provider.pk,
    ).exists()

    unauthorized = make_staff(email="unprivileged@example.test")
    request.user = unauthorized
    assert not provider_admin.has_change_permission(request)


def test_provider_decision_form_requires_confirmation(actors):
    provider = actors["doctor"].provider_profile
    provider.verification = "pending"
    provider.save(update_fields=["verification"])
    unconfirmed = ProviderVerificationForm(instance=provider, data={"verification": "approved"})
    assert not unconfirmed.is_valid()
    assert "confirm_verification_decision" in unconfirmed.errors

    confirmed = ProviderVerificationForm(
        instance=provider,
        data={"verification": "approved", "confirm_verification_decision": "on"},
    )
    assert confirmed.is_valid()


def test_operational_admin_pages_are_read_only_and_exclude_clinical_admin():
    staff = make_staff(permissions=("marketplace.view_appointment",))
    client = Client()
    client.force_login(staff)
    assert client.get("/admin/marketplace/appointment/").status_code == 200
    appointment_admin = admin.site._registry[m.Appointment]
    request = type("Request", (), {"user": staff})()
    assert not appointment_admin.has_change_permission(request)
    assert m.MedicalRecord not in admin.site._registry
    assert m.Message not in admin.site._registry


def test_conversation_admin_shows_metadata_without_message_body(actors):
    staff = make_staff(permissions=("marketplace.view_conversation",))
    first, second = sorted((actors["patient"], actors["doctor"]), key=lambda user: user.pk)
    conversation = m.Conversation.objects.create(first=first, second=second)
    m.Message.objects.create(conversation=conversation, sender=first, text="private body must not appear")

    client = Client()
    client.force_login(staff)
    response = client.get("/admin/marketplace/conversation/")
    assert response.status_code == 200
    assert b"private body must not appear" not in response.content
    assert f"Account #{first.pk}".encode() in response.content


def test_content_moderator_does_not_get_message_report_reason(actors):
    staff = make_staff(permissions=("marketplace.view_contentreport", "marketplace.change_contentreport"))
    first, second = sorted((actors["patient"], actors["doctor"]), key=lambda user: user.pk)
    conversation = m.Conversation.objects.create(first=first, second=second)
    m.ContentReport.objects.create(
        reporter=first, conversation=conversation, reason="sensitive message context"
    )

    client = Client()
    client.force_login(staff)
    response = client.get("/admin/marketplace/contentreport/")
    assert response.status_code == 200
    assert b"sensitive message context" not in response.content
    report_admin = admin.site._registry[m.ContentReport]
    request = type("Request", (), {"user": staff})()
    assert report_admin.get_queryset(request).count() == 0


def test_user_admin_prevents_staff_from_escalating_privileges():
    staff = make_staff(permissions=("accounts.view_user", "accounts.manage_account_status"))
    request = type("Request", (), {"user": staff})()
    account_admin = admin.site._registry[User]
    fieldsets = account_admin.get_fieldsets(
        request,
        obj=User.objects.create_user(
            email="patient-target@example.test", password="Strong!Pass2026", full_name="Target"
        ),
    )
    flattened = {field for _, options in fieldsets for field in options["fields"]}
    assert not {"is_staff", "is_superuser", "groups", "user_permissions"} & flattened
    assert "role" in flattened
    assert "role" in account_admin.get_readonly_fields(request)
    assert not account_admin.has_change_password_permission(request)


def test_account_suspension_action_requires_confirmation_and_audits_change():
    staff = make_staff(permissions=("accounts.view_user", "accounts.manage_account_status"))
    target = User.objects.create_user(
        email="suspend-target@example.test", password="Strong!Pass2026", full_name="Target"
    )
    client = Client()
    client.force_login(staff)
    initial_post = {"action": "suspend_selected", "index": "0", "_selected_action": [str(target.pk)]}

    confirmation = client.post("/admin/accounts/user/", initial_post)
    assert confirmation.status_code == 200
    assert b"Confirm suspend" in confirmation.content
    target.refresh_from_db()
    assert target.is_active

    response = client.post("/admin/accounts/user/", {**initial_post, "confirm_status_change": "yes"})
    assert response.status_code == 302
    target.refresh_from_db()
    assert not target.is_active
    assert m.AuditEvent.objects.filter(actor=staff, action="account.suspend", object_id=target.pk).exists()


def test_advertisement_form_rejects_invalid_scheme_and_date_order():
    form = AdvertisementForm(
        data={
            "title": "Test banner",
            "description": "",
            "destination_url": "javascript:alert(1)",
            "placement": "homepage",
            "starts_at": "2026-10-21 10:00",
            "ends_at": "2026-10-20 10:00",
            "active": "on",
        }
    )
    assert not form.is_valid()
    assert "destination_url" in form.errors or "__all__" in form.errors


def test_dashboard_metrics_use_database_records_and_only_granted_sections(actors, chamber, future):
    staff = make_staff(
        permissions=("accounts.view_user", "marketplace.view_appointment", "marketplace.verify_provider")
    )
    appointment = m.Appointment.objects.create(
        patient=actors["patient"],
        provider=actors["doctor"].provider_profile,
        chamber=chamber,
        starts_at=future,
        ends_at=future + timedelta(minutes=15),
        status="requested",
        fee="500",
        expires_at=future,
    )
    request = type("Request", (), {"user": staff, "GET": {}, "path": "/admin/"})()
    context = dashboard_callback(request, {})
    metrics = {item["label"]: item["value"] for item in context["operations_metrics"]}
    assert metrics["Appointment requests"] == m.Appointment.objects.filter(status="requested").count() == 1
    assert metrics["Patients"] == User.objects.filter(role="patient", is_staff=False).count()
    assert (
        metrics["Doctors awaiting review"]
        == m.ProviderProfile.objects.filter(user__role="doctor", verification="pending").count()
    )
    assert len(context["operations_charts"][0]["series"]) == 30
    verification_chart = next(
        chart for chart in context["operations_charts"] if chart["title"] == "Provider verification decisions"
    )
    assert len(verification_chart["series"]) == 30
    assert appointment.pk


def test_setup_admin_groups_is_idempotent():
    from django.core.management import call_command

    call_command("setup_admin_groups", verbosity=0)
    first = {
        group.name: set(group.permissions.values_list("codename", flat=True)) for group in Group.objects.all()
    }
    call_command("setup_admin_groups", verbosity=0)
    second = {
        group.name: set(group.permissions.values_list("codename", flat=True)) for group in Group.objects.all()
    }
    assert second == first
    assert "view_medicalrecord" not in second["Operations Staff"]
