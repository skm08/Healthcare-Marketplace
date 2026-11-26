from uuid import uuid4

from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models


def avatar_path(instance, filename):
    return f"avatars/{uuid4().hex}.jpg"


class AccountManager(UserManager):
    def create_user(self, username=None, email=None, password=None, **extra_fields):
        email = (email or username or "").strip().lower()
        return super().create_user(username or uuid4().hex, email, password, **extra_fields)

    def create_superuser(self, username=None, email=None, password=None, **extra_fields):
        email = (email or username or "").strip().lower()
        return super().create_superuser(username or email, email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        PATIENT = "patient", "Patient"
        DOCTOR = "doctor", "Doctor"
        CENTER = "center", "Diagnostic center"

    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=150)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.PATIENT)
    phone = models.CharField(max_length=16, blank=True)
    phone_verified = models.BooleanField(default=False, editable=False)
    district = models.CharField(max_length=60, blank=True)
    address = models.CharField(max_length=500, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(
        max_length=20,
        blank=True,
        choices=[
            ("female", "Female"),
            ("male", "Male"),
            ("other", "Other"),
            ("undisclosed", "Prefer not to say"),
        ],
    )
    avatar = models.ImageField(upload_to=avatar_path, blank=True)
    email_verified = models.BooleanField(default=False, editable=False)
    updated_at = models.DateTimeField(auto_now=True)
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username", "full_name"]
    objects = AccountManager()

    class Meta:
        permissions = [("manage_account_status", "Can suspend and reactivate marketplace accounts")]


class RateLimitBucket(models.Model):
    """Shared, atomic limits for registration/recovery, even with multiple app workers."""

    key = models.CharField(max_length=64, unique=True)
    window_start = models.DateTimeField()
    count = models.PositiveIntegerField(default=0)
