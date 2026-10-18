from axes.decorators import axes_dispatch
from django.conf import settings
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.debug import sensitive_post_parameters
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import User
from .serializers import (
    DISTRICTS,
    EmailSerializer,
    LoginSerializer,
    PasswordChangeSerializer,
    RegisterSerializer,
    ResetConfirmSerializer,
    TokenSerializer,
    UserSerializer,
)
from .services import change_password, limit_auth, reset_password, send_verification


@method_decorator(csrf_protect, name="dispatch")
@method_decorator(sensitive_post_parameters("password", "new_password", "old_password"), name="dispatch")
class PublicAuthView(APIView):
    permission_classes = [permissions.AllowAny]


class CSRFView(PublicAuthView):
    @method_decorator(ensure_csrf_cookie)
    @extend_schema(responses={200: dict})
    def get(self, request):
        return Response(
            {
                "csrfToken": get_token(request),
                "email_verification_required": settings.REQUIRE_EMAIL_VERIFICATION,
            }
        )


class RegisterView(PublicAuthView):
    @extend_schema(request=RegisterSerializer, responses={201: UserSerializer})
    def post(self, request):
        limit_auth(request, "register", 10)
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = serializer.save()
        except IntegrityError:
            raise serializers.ValidationError(
                {"email": "Unable to register this email. Try account recovery."}
            ) from None
        if settings.REQUIRE_EMAIL_VERIFICATION:
            send_verification(user)
        return Response(
            UserSerializer(user, context={"request": request}).data, status=status.HTTP_201_CREATED
        )


@method_decorator(axes_dispatch, name="dispatch")
class LoginView(PublicAuthView):
    @extend_schema(request=LoginSerializer, responses=UserSerializer)
    def post(self, request):
        limit_auth(request, "login", 60)
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request,
            username=serializer.validated_data["email"].lower(),
            password=serializer.validated_data["password"],
        )
        if user is None:
            return Response({"detail": "Invalid credentials or account unavailable."}, status=400)
        if settings.REQUIRE_EMAIL_VERIFICATION and not user.email_verified:
            return Response({"detail": "Verify your email before signing in."}, status=403)
        login(request, user)
        return Response(UserSerializer(user, context={"request": request}).data)


class LogoutView(APIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        logout(request)
        return Response(status=204)


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user

    @transaction.atomic
    def perform_update(self, serializer):
        from apps.marketplace.models import ProviderProfile

        changed_name = (
            serializer.validated_data.get("full_name", self.request.user.full_name)
            != self.request.user.full_name
        )
        provider = ProviderProfile.objects.select_for_update().filter(user=self.request.user).first()
        serializer.save()
        if provider and changed_name:
            provider.verification = "pending"
            provider.save(update_fields=["verification", "updated_at"])


@method_decorator(sensitive_post_parameters("old_password", "new_password"), name="dispatch")
class PasswordChangeView(APIView):
    @extend_schema(request=PasswordChangeSerializer, responses={204: None})
    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated_user = change_password(request.user, **serializer.validated_data)
        update_session_auth_hash(request, updated_user)
        return Response(status=204)


class PasswordResetView(PublicAuthView):
    @extend_schema(request=EmailSerializer, responses={200: dict})
    def post(self, request):
        limit_auth(request, "recovery", 10)
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(email=serializer.validated_data["email"].lower(), is_active=True).first()
        if user and user.has_usable_password():
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            link = f"{settings.PUBLIC_ORIGIN}/reset-password?uid={uid}&token={token}"
            send_mail(
                "Reset your Shastho password",
                f"Reset your password within one hour: {link}",
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
            )
        return Response({"detail": "If this account is eligible, recovery instructions have been sent."})


class PasswordResetConfirmView(PublicAuthView):
    @extend_schema(request=ResetConfirmSerializer, responses={204: None})
    def post(self, request):
        limit_auth(request, "reset-confirm", 20)
        serializer = ResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        reset_password(data["uid"], data["token"], data["new_password"])
        return Response(status=204)


class VerifyEmailView(PublicAuthView):
    @extend_schema(request=TokenSerializer, responses={204: None})
    def post(self, request):
        serializer = TokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            data = signing.loads(serializer.validated_data["token"], salt="verify-email", max_age=86400)
            user = User.objects.get(pk=data["id"], email=data["email"], is_active=True)
        except (signing.BadSignature, User.DoesNotExist, KeyError):
            raise serializers.ValidationError({"token": "Invalid or expired verification link."}) from None
        user.email_verified = True
        user.save(update_fields=["email_verified"])
        return Response(status=204)


class ResendVerificationView(PublicAuthView):
    @extend_schema(request=EmailSerializer, responses={200: dict})
    def post(self, request):
        limit_auth(request, "verify", 5)
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(
            email=serializer.validated_data["email"].lower(), is_active=True, email_verified=False
        ).first()
        if user:
            send_verification(user)
        return Response({"detail": "If eligible, a verification email has been sent."})


class DistrictView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(responses={200: dict})
    def get(self, request):
        return Response({"districts": DISTRICTS})
