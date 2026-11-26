"""Same-origin deployment. Production configuration deliberately fails closed."""

import os
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.templatetags.static import static

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=""):
    secret_file = os.environ.get(f"{name}_FILE")
    return Path(secret_file).read_text().strip() if secret_file else os.environ.get(name, default)


DEBUG = env("DJANGO_DEBUG", "False").lower() == "true"
SECRET_KEY = env("DJANGO_SECRET_KEY")
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
CSRF_TRUSTED_ORIGINS = [x for x in env("DJANGO_CSRF_TRUSTED_ORIGINS").split(",") if x]
if not SECRET_KEY or (not DEBUG and (len(SECRET_KEY) < 50 or "replace" in SECRET_KEY.lower())):
    raise ImproperlyConfigured("Provide a random DJANGO_SECRET_KEY (at least 50 characters in production).")
if not DEBUG and ("*" in ALLOWED_HOSTS or not CSRF_TRUSTED_ORIGINS):
    raise ImproperlyConfigured("Production requires explicit hosts and HTTPS CSRF trusted origins.")
if not DEBUG and any(not origin.startswith("https://") for origin in CSRF_TRUSTED_ORIGINS):
    raise ImproperlyConfigured("Production CSRF origins must use HTTPS.")

INSTALLED_APPS = [
    "unfold.apps.BasicAppConfig",
    "unfold.contrib.inlines",
    "apps.core.admin_config.HealthcareAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "axes",
    "apps.accounts",
    "apps.core",
    "apps.marketplace",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.PrivacyHeadersMiddleware",
    "axes.middleware.AxesMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

UNFOLD = {
    "SITE_TITLE": "Healthcare Marketplace BD | Operations",
    "SITE_HEADER": "Healthcare Marketplace BD",
    "SITE_SUBHEADER": "Operations control center",
    "SITE_SYMBOL": "health_and_safety",
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": False,
    "BORDER_RADIUS": "10px",
    "COLORS": {
        "primary": {
            "50": "oklch(97.7% .016 181)",
            "100": "oklch(95.2% .035 181)",
            "200": "oklch(90.5% .065 181)",
            "300": "oklch(82.8% .095 181)",
            "400": "oklch(72.5% .105 181)",
            "500": "oklch(61.5% .095 181)",
            "600": "oklch(51.5% .082 181)",
            "700": "oklch(43.5% .070 181)",
            "800": "oklch(37.5% .060 181)",
            "900": "oklch(32.5% .052 181)",
            "950": "oklch(24.5% .042 181)",
        }
    },
    "DASHBOARD_CALLBACK": "apps.core.admin_dashboard.dashboard_callback",
    "STYLES": [lambda request: static("admin/css/healthcare-admin.css")],
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": False,
        "navigation": [
            {
                "title": "Overview",
                "separator": True,
                "collapsible": False,
                "items": [
                    {
                        "title": "Dashboard",
                        "icon": "dashboard",
                        "link": "/admin/",
                        "permission": "apps.core.admin_navigation.can_access_dashboard",
                    },
                ],
            },
            {
                "title": "User management",
                "collapsible": True,
                "items": [
                    {
                        "title": "All users",
                        "icon": "group",
                        "link": "/admin/accounts/user/",
                        "permission": "apps.core.admin_navigation.can_view_users",
                    },
                    {
                        "title": "Patients",
                        "icon": "person",
                        "link": "/admin/accounts/user/?role__exact=patient",
                        "permission": "apps.core.admin_navigation.can_view_users",
                    },
                    {
                        "title": "Doctors",
                        "icon": "medical_services",
                        "link": "/admin/accounts/user/?role__exact=doctor",
                        "permission": "apps.core.admin_navigation.can_view_users",
                    },
                    {
                        "title": "Diagnostic centers",
                        "icon": "biotech",
                        "link": "/admin/accounts/user/?role__exact=center",
                        "permission": "apps.core.admin_navigation.can_view_users",
                    },
                    {
                        "title": "Suspended accounts",
                        "icon": "person_off",
                        "link": "/admin/accounts/user/?is_active__exact=0",
                        "permission": "apps.core.admin_navigation.can_view_users",
                    },
                ],
            },
            {
                "title": "Provider verification",
                "collapsible": True,
                "items": [
                    {
                        "title": "Doctor and center profiles",
                        "icon": "verified_user",
                        "link": "/admin/marketplace/providerprofile/",
                        "permission": "apps.core.admin_navigation.can_verify_providers",
                    },
                    {
                        "title": "Pending doctor approvals",
                        "icon": "pending_actions",
                        "link": "/admin/marketplace/providerprofile/?verification__exact=pending&user__role__exact=doctor",
                        "permission": "apps.core.admin_navigation.can_verify_providers",
                    },
                    {
                        "title": "Pending center approvals",
                        "icon": "pending_actions",
                        "link": "/admin/marketplace/providerprofile/?verification__exact=pending&user__role__exact=center",
                        "permission": "apps.core.admin_navigation.can_verify_providers",
                    },
                    {
                        "title": "Private credentials",
                        "icon": "lock",
                        "link": "/admin/marketplace/credential/",
                        "permission": "apps.core.admin_navigation.can_verify_providers",
                    },
                ],
            },
            {
                "title": "Appointments and diagnostics",
                "collapsible": True,
                "items": [
                    {
                        "title": "Doctor appointments",
                        "icon": "event",
                        "link": "/admin/marketplace/appointment/",
                        "permission": "apps.core.admin_navigation.can_view_operations",
                    },
                    {
                        "title": "Requested appointments",
                        "icon": "event_available",
                        "link": "/admin/marketplace/appointment/?status__exact=requested",
                        "permission": "apps.core.admin_navigation.can_view_operations",
                    },
                    {
                        "title": "Diagnostic bookings",
                        "icon": "biotech",
                        "link": "/admin/marketplace/diagnosticbooking/",
                        "permission": "apps.core.admin_navigation.can_view_operations",
                    },
                    {
                        "title": "Requested diagnostics",
                        "icon": "pending_actions",
                        "link": "/admin/marketplace/diagnosticbooking/?status__exact=requested",
                        "permission": "apps.core.admin_navigation.can_view_operations",
                    },
                    {
                        "title": "Diagnostic services",
                        "icon": "labs",
                        "link": "/admin/marketplace/diagnostictest/",
                        "permission": "apps.core.admin_navigation.can_view_operations",
                    },
                ],
            },
            {
                "title": "Queue monitoring",
                "collapsible": True,
                "items": [
                    {
                        "title": "Service queues",
                        "icon": "format_list_numbered",
                        "link": "/admin/marketplace/servicequeue/",
                        "permission": "apps.core.admin_navigation.can_view_operations",
                    },
                    {
                        "title": "Queue entries",
                        "icon": "more_time",
                        "link": "/admin/marketplace/queueentry/",
                        "permission": "apps.core.admin_navigation.can_view_operations",
                    },
                ],
            },
            {
                "title": "Content moderation",
                "collapsible": True,
                "items": [
                    {
                        "title": "Posts",
                        "icon": "article",
                        "link": "/admin/marketplace/post/",
                        "permission": "apps.core.admin_navigation.can_moderate_content",
                    },
                    {
                        "title": "Patient posts",
                        "icon": "patient_list",
                        "link": "/admin/marketplace/post/?author__role__exact=patient",
                        "permission": "apps.core.admin_navigation.can_moderate_content",
                    },
                    {
                        "title": "Doctor posts",
                        "icon": "medical_services",
                        "link": "/admin/marketplace/post/?author__role__exact=doctor",
                        "permission": "apps.core.admin_navigation.can_moderate_content",
                    },
                    {
                        "title": "Comments",
                        "icon": "comment",
                        "link": "/admin/marketplace/comment/",
                        "permission": "apps.core.admin_navigation.can_moderate_content",
                    },
                    {
                        "title": "Doctor reviews",
                        "icon": "star",
                        "link": "/admin/marketplace/review/",
                        "permission": "apps.core.admin_navigation.can_moderate_content",
                    },
                    {
                        "title": "Center reviews",
                        "icon": "reviews",
                        "link": "/admin/marketplace/diagnosticreview/",
                        "permission": "apps.core.admin_navigation.can_moderate_content",
                    },
                    {
                        "title": "Reactions",
                        "icon": "favorite",
                        "link": "/admin/marketplace/reaction/",
                        "permission": "apps.core.admin_navigation.can_view_social_metadata",
                    },
                    {
                        "title": "Doctor follows",
                        "icon": "group_add",
                        "link": "/admin/marketplace/follow/",
                        "permission": "apps.core.admin_navigation.can_view_social_metadata",
                    },
                    {
                        "title": "Content and abuse reports",
                        "icon": "flag",
                        "link": "/admin/marketplace/contentreport/",
                        "permission": "apps.core.admin_navigation.can_moderate_content",
                    },
                ],
            },
            {
                "title": "Communication metadata",
                "collapsible": True,
                "items": [
                    {
                        "title": "Conversations",
                        "icon": "forum",
                        "link": "/admin/marketplace/conversation/",
                        "permission": "apps.core.admin_navigation.can_review_conversations",
                    },
                ],
            },
            {
                "title": "Advertisements",
                "collapsible": True,
                "items": [
                    {
                        "title": "Campaigns",
                        "icon": "campaign",
                        "link": "/admin/marketplace/advertisement/",
                        "permission": "apps.core.admin_navigation.can_manage_ads",
                    },
                    {
                        "title": "Active campaigns",
                        "icon": "check_circle",
                        "link": "/admin/marketplace/advertisement/?campaign_state=active",
                        "permission": "apps.core.admin_navigation.can_manage_ads",
                    },
                    {
                        "title": "Expired campaigns",
                        "icon": "history",
                        "link": "/admin/marketplace/advertisement/?campaign_state=expired",
                        "permission": "apps.core.admin_navigation.can_manage_ads",
                    },
                ],
            },
            {
                "title": "Monitoring and security",
                "collapsible": True,
                "items": [
                    {
                        "title": "Audit events",
                        "icon": "policy",
                        "link": "/admin/marketplace/auditevent/",
                        "permission": "apps.core.admin_navigation.can_review_audit",
                    },
                ],
            },
        ],
    },
}
WSGI_APPLICATION = "config.wsgi.application"
if env("DATABASE_ENGINE", "mysql") == "sqlite":
    if not DEBUG:
        raise ImproperlyConfigured("SQLite is permitted only for development fallback checks.")
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": env("MYSQL_DATABASE", "healthcare"),
            "USER": env("MYSQL_USER", "healthcare"),
            "PASSWORD": env("MYSQL_PASSWORD"),
            "HOST": env("MYSQL_HOST", "db"),
            "PORT": env("MYSQL_PORT", "3306"),
            "CONN_MAX_AGE": 60,
            "OPTIONS": {
                "charset": "utf8mb4",
                "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
                "isolation_level": "read committed",
            },
            "TEST": {"CHARSET": "utf8mb4"},
        }
    }
AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = ["axes.backends.AxesStandaloneBackend", "django.contrib.auth.backends.ModelBackend"]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(minutes=30)
AXES_LOCKOUT_PARAMETERS = ["username", "ip_address"]
AXES_RESET_ON_SUCCESS = True
AXES_CLIENT_IP_CALLABLE = "apps.core.security.client_ip"
AXES_LOCKOUT_CALLABLE = "apps.core.security.lockout"
LANGUAGE_CODE = "en"
TIME_ZONE = "Asia/Dhaka"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = Path(env("STATIC_ROOT", str(BASE_DIR / "staticfiles")))
MEDIA_URL = "/media/public/"
MEDIA_ROOT = Path(env("MEDIA_ROOT", str(BASE_DIR / "media/public")))
PRIVATE_MEDIA_ROOT = Path(env("PRIVATE_MEDIA_ROOT", str(BASE_DIR / "media/private")))
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 12
SESSION_SAVE_EVERY_REQUEST = False
SECURE_SSL_REDIRECT = not DEBUG
SECURE_REDIRECT_EXEMPT = [r"^api/v1/health/$"]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_HSTS_PRELOAD = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
PASSWORD_RESET_TIMEOUT = 3600
EMAIL_BACKEND = env(
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend"
    if DEBUG
    else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = env("EMAIL_HOST")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD")
EMAIL_USE_TLS = env("EMAIL_USE_TLS", "True").lower() == "true"
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "no-reply@localhost")
PUBLIC_ORIGIN = env("PUBLIC_ORIGIN", "http://localhost:5173" if DEBUG else "")
REQUIRE_EMAIL_VERIFICATION = env("REQUIRE_EMAIL_VERIFICATION", "False" if DEBUG else "True").lower() == "true"
BOOKING_HORIZON_DAYS = int(env("BOOKING_HORIZON_DAYS", "60"))
PENDING_EXPIRY_HOURS = int(env("PENDING_EXPIRY_HOURS", "24"))
CANCELLATION_NOTICE_HOURS = int(env("CANCELLATION_NOTICE_HOURS", "2"))
QUEUE_FRESHNESS_MINUTES = int(env("QUEUE_FRESHNESS_MINUTES", "30"))
CLINICAL_RETENTION_YEARS = int(env("CLINICAL_RETENTION_YEARS", "10"))
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "120/hour",
        "user": "1200/hour",
        "auth": "20/hour",
        "message": "60/minute",
        "conversation": "10/hour",
        "messages": "60/minute",
        "conversations": "10/hour",
        "content": "30/hour",
    },
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
}
SPECTACULAR_SETTINGS = {
    "TITLE": "Shastho Healthcare Marketplace API",
    "VERSION": "1.0.0",
    "DESCRIPTION": "Bangladesh healthcare coordination. No emergency service or automated medical advice.",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
}
