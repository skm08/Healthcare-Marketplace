from datetime import timedelta
from io import BytesIO
from urllib.parse import parse_qs, urlparse

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from apps.accounts.models import RateLimitBucket
from apps.accounts.serializers import normalize_phone

pytestmark = pytest.mark.django_db
PASSWORD = "StrongDemo!Pass847"


def registration(**kwargs):
    data = {
        "email": "fictional@example.test",
        "password": PASSWORD,
        "full_name": "Fictional Patient",
        "role": "patient",
        "phone": "01712345678",
    }
    data.update(kwargs)
    return data


@pytest.mark.parametrize("role", ["patient", "doctor", "center"])
def test_register_roles_and_normalized_phone(api, role):
    response = api.post("/api/v1/auth/register/", registration(role=role), format="json")
    assert response.status_code == 201, response.data
    user = get_user_model().objects.get()
    assert user.role == role and user.phone == "+8801712345678"
    assert user.check_password(PASSWORD)
    assert not user.phone_verified and not user.is_staff
    assert "password" not in response.data


@pytest.mark.parametrize(
    "payload",
    [{"is_staff": True}, {"is_superuser": True}, {"email_verified": True}, {"phone_verified": True}],
)
def test_registration_privilege_fields_ignored(api, payload):
    assert api.post("/api/v1/auth/register/", registration(**payload), format="json").status_code == 201
    user = get_user_model().objects.get()
    assert not any([user.is_staff, user.is_superuser, user.email_verified, user.phone_verified])


@pytest.mark.parametrize(
    "payload",
    [
        {"role": "admin"},
        {"password": "123"},
        {"phone": "+14155552671"},
        {"email": "bad"},
        {"date_of_birth": "2999-01-01"},
        {"district": "Unknown"},
    ],
)
def test_invalid_registration(api, payload):
    assert api.post("/api/v1/auth/register/", registration(**payload), format="json").status_code == 400
    assert not get_user_model().objects.exists()


def test_duplicate_email_case_insensitive(api):
    assert api.post("/api/v1/auth/register/", registration(), format="json").status_code == 201
    assert (
        api.post(
            "/api/v1/auth/register/", registration(email="FICTIONAL@example.test"), format="json"
        ).status_code
        == 400
    )


def test_session_login_logout(api, user_factory):
    user = user_factory()
    assert api.get("/api/v1/auth/me/").status_code == 403
    response = api.post("/api/v1/auth/login/", {"email": user.email, "password": PASSWORD})
    assert response.status_code == 200
    assert response.cookies["sessionid"]["httponly"]
    assert api.get("/api/v1/auth/me/").data["id"] == user.pk
    assert api.post("/api/v1/auth/logout/", {}).status_code == 204
    assert api.get("/api/v1/auth/me/").status_code == 403


def test_csrf_enforced_for_anonymous_login_registration_and_authenticated_update(user_factory):
    user = user_factory()
    client = APIClient(enforce_csrf_checks=True)
    assert client.post("/api/v1/auth/login/", {"email": user.email, "password": PASSWORD}).status_code == 403
    assert client.post("/api/v1/auth/register/", registration()).status_code == 403
    client.get("/api/v1/auth/csrf/")
    token = client.cookies["csrftoken"].value
    assert (
        client.post(
            "/api/v1/auth/login/", {"email": user.email, "password": PASSWORD}, HTTP_X_CSRFTOKEN=token
        ).status_code
        == 200
    )
    assert client.patch("/api/v1/auth/me/", {"full_name": "Updated"}).status_code == 403
    token = client.cookies["csrftoken"].value
    assert (
        client.patch("/api/v1/auth/me/", {"full_name": "Updated"}, HTTP_X_CSRFTOKEN=token).status_code == 200
    )
    assert client.post("/api/v1/auth/logout/", {}).status_code == 403


def test_profile_cannot_change_identity_or_privileges(api, user_factory):
    user = user_factory()
    api.force_authenticate(user)
    response = api.patch(
        "/api/v1/auth/me/",
        {"role": "doctor", "email": "new@example.test", "is_staff": True, "full_name": "New name"},
        format="json",
    )
    assert response.status_code == 200
    user.refresh_from_db()
    assert user.full_name == "New name" and user.role == "patient" and not user.is_staff
    assert user.email != "new@example.test"


def test_suspended_user_session_rejected(api, user_factory):
    user = user_factory()
    api.post("/api/v1/auth/login/", {"email": user.email, "password": PASSWORD})
    user.is_active = False
    user.save()
    assert api.get("/api/v1/auth/me/").status_code == 403
    assert api.post("/api/v1/auth/login/", {"email": user.email, "password": PASSWORD}).status_code == 400


def test_database_login_lockout(api, user_factory):
    user = user_factory()
    for _ in range(5):
        api.post("/api/v1/auth/login/", {"email": user.email, "password": "wrong"})
    assert api.post("/api/v1/auth/login/", {"email": user.email, "password": PASSWORD}).status_code == 429


def test_password_change_invalidates_other_sessions(user_factory):
    user = user_factory()
    clients = [APIClient(), APIClient()]
    for client in clients:
        client.post("/api/v1/auth/login/", {"email": user.email, "password": PASSWORD})
    assert (
        clients[0]
        .post("/api/v1/auth/password-change/", {"old_password": "wrong", "new_password": "Changed!Pass847"})
        .status_code
        == 400
    )
    assert (
        clients[0]
        .post("/api/v1/auth/password-change/", {"old_password": PASSWORD, "new_password": "Changed!Pass847"})
        .status_code
        == 204
    )
    assert clients[0].get("/api/v1/auth/me/").status_code == 200
    assert clients[1].get("/api/v1/auth/me/").status_code == 403


def test_reset_generic_response_and_single_use_token(api, user_factory):
    user = user_factory()
    known = api.post("/api/v1/auth/password-reset/", {"email": user.email})
    unknown = api.post("/api/v1/auth/password-reset/", {"email": "absent@example.test"})
    assert known.data == unknown.data and len(mail.outbox) == 1
    link = mail.outbox[0].body.split()[-1]
    query = parse_qs(urlparse(link).query)
    body = {"uid": query["uid"][0], "token": query["token"][0], "new_password": "Changed!Pass847"}
    assert api.post("/api/v1/auth/password-reset-confirm/", body).status_code == 204
    assert api.post("/api/v1/auth/password-reset-confirm/", body).status_code == 400
    assert api.post("/api/v1/auth/password-reset-confirm/", {**body, "uid": "bad"}).status_code == 400


def test_email_verification_required_and_signed(api, settings):
    settings.REQUIRE_EMAIL_VERIFICATION = True
    assert api.post("/api/v1/auth/register/", registration(), format="json").status_code == 201
    assert (
        api.post("/api/v1/auth/login/", {"email": "fictional@example.test", "password": PASSWORD}).status_code
        == 403
    )
    token = parse_qs(urlparse(mail.outbox[0].body.split()[-1]).query)["token"][0]
    assert api.post("/api/v1/auth/verify-email/", {"token": token + "bad"}).status_code == 400
    assert api.post("/api/v1/auth/verify-email/", {"token": token}).status_code == 204
    assert (
        api.post("/api/v1/auth/login/", {"email": "fictional@example.test", "password": PASSWORD}).status_code
        == 200
    )


def test_recovery_atomic_rate_limit_and_expiry(api):
    for _ in range(10):
        assert api.post("/api/v1/auth/password-reset/", {"email": "absent@example.test"}).status_code == 200
    assert api.post("/api/v1/auth/password-reset/", {"email": "absent@example.test"}).status_code == 429
    RateLimitBucket.objects.update(window_start=timezone.now() - timedelta(hours=2))
    assert api.post("/api/v1/auth/password-reset/", {"email": "absent@example.test"}).status_code == 200


def test_avatar_reencoded_and_invalid_file_rejected(api, user_factory):
    user = user_factory()
    api.force_authenticate(user)
    image = BytesIO()
    Image.new("RGB", (20, 20), "red").save(image, "PNG")
    upload = SimpleUploadedFile("photo.png", image.getvalue(), content_type="image/png")
    response = api.patch("/api/v1/auth/me/", {"avatar": upload}, format="multipart")
    assert response.status_code == 200, response.data
    user.refresh_from_db()
    assert user.avatar.name.endswith(".jpg")
    bad = SimpleUploadedFile("evil.svg", b'<svg onload="alert(1)"/>', content_type="image/svg+xml")
    assert api.patch("/api/v1/auth/me/", {"avatar": bad}, format="multipart").status_code == 400


def test_districts_public_and_health(api):
    assert len(api.get("/api/v1/districts/").data["districts"]) == 64
    assert api.get("/api/v1/health/").status_code == 200


def test_phone_empty():
    assert normalize_phone("") == ""


def test_provider_name_change_requires_new_verification(api, user_factory):
    from apps.marketplace.models import ProviderProfile

    doctor = user_factory(role="doctor")
    provider = ProviderProfile.objects.create(user=doctor, verification="approved")
    api.force_authenticate(doctor)
    assert api.patch("/api/v1/auth/me/", {"address": "Updated address"}).status_code == 200
    provider.refresh_from_db()
    assert provider.verification == "approved"
    assert api.patch("/api/v1/auth/me/", {"full_name": "Changed professional name"}).status_code == 200
    provider.refresh_from_db()
    assert provider.verification == "pending"


@pytest.mark.parametrize(
    "path,payload",
    [
        ("login", {"email": "person@example.test", "password": "x" * 1025}),
        ("password-reset-confirm", {"uid": "x" * 65, "token": "x", "new_password": PASSWORD}),
        ("verify-email", {"token": "x" * 513}),
    ],
)
def test_auth_input_bounds(api, path, payload):
    assert api.post(f"/api/v1/auth/{path}/", payload).status_code == 400


def test_reset_invalid_large_user_id(api):
    from django.utils.http import urlsafe_base64_encode

    response = api.post(
        "/api/v1/auth/password-reset-confirm/",
        {
            "uid": urlsafe_base64_encode(b"999999999999999999999999999999"),
            "token": "invalid",
            "new_password": PASSWORD,
        },
    )
    assert response.status_code == 400
