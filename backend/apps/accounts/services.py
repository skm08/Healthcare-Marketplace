import hashlib
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from rest_framework.exceptions import Throttled, ValidationError

from apps.core.security import client_ip

from .models import RateLimitBucket, User


@transaction.atomic
def reset_password(uid, token, password):
    """Consume a recovery token under the user lock, including concurrent requests."""
    try:
        pk = int(force_str(urlsafe_base64_decode(uid)))
        if not 0 < pk <= 9223372036854775807:
            raise ValueError()
        user = User.objects.select_for_update().get(pk=pk, is_active=True)
    except (User.DoesNotExist, ValueError, TypeError, OverflowError, UnicodeDecodeError):
        raise ValidationError({"token": "Invalid or expired recovery link."}) from None
    if not default_token_generator.check_token(user, token):
        raise ValidationError({"token": "Invalid or expired recovery link."})
    validate_password(password, user)
    user.set_password(password)
    user.save(update_fields=["password"])


@transaction.atomic
def change_password(user, old_password, new_password):
    locked = User.objects.select_for_update().get(pk=user.pk, is_active=True)
    if not locked.check_password(old_password):
        raise ValidationError({"old_password": "Incorrect current password."})
    validate_password(new_password, locked)
    locked.set_password(new_password)
    locked.save(update_fields=["password"])
    return locked


def limit_auth(request, purpose, limit=20):
    ip = client_ip(request) or "unknown"
    key = hashlib.sha256(f"{purpose}:{ip}".encode()).hexdigest()
    now = timezone.now()
    with transaction.atomic():
        RateLimitBucket.objects.get_or_create(key=key, defaults={"window_start": now})
        bucket = RateLimitBucket.objects.select_for_update().get(key=key)
        if now - bucket.window_start >= timedelta(hours=1):
            bucket.count = 0
            bucket.window_start = now
        if bucket.count >= limit:
            raise Throttled(wait=3600)
        bucket.count += 1
        bucket.save(update_fields=["count", "window_start"])


def send_verification(user):
    token = signing.dumps({"id": user.pk, "email": user.email}, salt="verify-email")
    link = f"{settings.PUBLIC_ORIGIN}/verify-email?token={token}"
    send_mail(
        "Verify your Shastho email",
        f"Verify your email within 24 hours: {link}",
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
    )
