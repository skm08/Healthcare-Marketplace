import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def user_factory(db):
    def create(role="patient", **kwargs):
        number = get_user_model().objects.count() + 1
        values = {
            "email": f"user{number}@example.test",
            "full_name": f"Fictional User {number}",
            "role": role,
            "password": "StrongDemo!Pass847",
            "email_verified": True,
        }
        values.update(kwargs)
        return get_user_model().objects.create_user(**values)

    return create


@pytest.fixture(autouse=True)
def isolate_files_and_email(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "public"
    settings.PRIVATE_MEDIA_ROOT = tmp_path / "private"
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    settings.REQUIRE_EMAIL_VERIFICATION = False
    from django.core.cache import cache

    cache.clear()
