from django.conf import settings
from django.http import JsonResponse


def client_ip(request):
    # Only the production proxy can reach Gunicorn. Caddy overwrites this header.
    if not settings.DEBUG:
        return request.META.get("HTTP_X_REAL_IP", request.META.get("REMOTE_ADDR"))
    return request.META.get("REMOTE_ADDR")


def lockout(request, credentials=None, *args, **kwargs):
    return JsonResponse({"detail": "Too many sign-in attempts. Try again later."}, status=429)
