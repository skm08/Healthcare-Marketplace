import pytest
from django.urls import reverse

from apps.marketplace import models as m

pytestmark = pytest.mark.django_db


def test_provider_identity_change_returns_to_pending_and_cannot_escalate(actors, client):
    provider = actors["doctor"].provider_profile
    client.force_authenticate(actors["doctor"])

    response = client.patch(
        reverse("provider-me"),
        {"bmdc": "FICTIONAL-NEW-01", "verification": "approved"},
        format="json",
    )

    assert response.status_code == 200
    provider.refresh_from_db()
    assert provider.bmdc == "FICTIONAL-NEW-01"
    assert provider.verification == "pending"


def test_provider_non_identity_edit_preserves_current_verification(actors, client):
    provider = actors["doctor"].provider_profile
    client.force_authenticate(actors["doctor"])

    response = client.patch(reverse("provider-me"), {"biography": "Updated bio"}, format="json")

    assert response.status_code == 200
    provider.refresh_from_db()
    assert provider.biography == "Updated bio"
    assert provider.verification == "approved"


def test_admin_verification_save_changes_only_verification(actors):
    from types import SimpleNamespace

    from django.contrib import admin

    from apps.marketplace.admin import ProviderAdmin

    provider = actors["doctor"].provider_profile
    stale_instance = m.ProviderProfile.objects.get(pk=provider.pk)
    provider.biography = "Concurrent biography"
    provider.save(update_fields=["biography"])
    stale_instance.verification = "rejected"
    request = SimpleNamespace(user=actors["doctor"])
    ProviderAdmin(m.ProviderProfile, admin.site).save_model(request, stale_instance, None, True)
    provider.refresh_from_db()
    assert provider.verification == "rejected"
    assert provider.biography == "Concurrent biography"
