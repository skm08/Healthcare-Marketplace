"""Permission-aware, aggregate-only operations dashboard for Django Unfold."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.urls import reverse
from django.utils import timezone

from apps.core import admin_navigation as can
from apps.marketplace import models as m


def _count(queryset):
    return queryset.count()


def _series(queryset, date_field, days, *, filters=None):
    end = timezone.localdate()
    start = end - timedelta(days=days - 1)
    values = queryset.filter(**{f"{date_field}__date__gte": start, f"{date_field}__date__lte": end})
    if filters:
        values = values.filter(**filters)
    rows = {
        item["day"]: item["total"]
        for item in values.annotate(day=TruncDate(date_field)).values("day").annotate(total=Count("pk"))
    }
    return _chart_points(
        [
            {
                "label": (start + timedelta(days=i)).strftime("%b %d"),
                "value": rows.get(start + timedelta(days=i), 0),
            }
            for i in range(days)
        ]
    )


def _chart_points(points):
    maximum = max((point["value"] for point in points), default=0)
    return [dict(point, percent=round(point["value"] * 100 / maximum) if maximum else 0) for point in points]


def dashboard_callback(request, context):
    """Inject totals only for the domains visible to the logged-in staff member."""
    if not can.can_access_dashboard(request):
        return context

    days = 7 if request.GET.get("range") == "7" else 30
    today = timezone.localdate()
    now = timezone.now()
    User = get_user_model()
    metrics = []
    charts = []
    approvals = []
    recent_approvals = []
    flagged = []
    activity = []

    if can.can_view_users(request):
        users = User.objects.all()
        for role, title in (("patient", "Patients"), ("doctor", "Doctors"), ("center", "Diagnostic centers")):
            metrics.append(
                {"label": title, "value": _count(users.filter(role=role, is_staff=False)), "tone": "teal"}
            )
        metrics.extend(
            [
                {"label": "Active accounts", "value": _count(users.filter(is_active=True)), "tone": "green"},
                {
                    "label": "Suspended accounts",
                    "value": _count(users.filter(is_active=False, is_staff=False)),
                    "tone": "amber",
                },
            ]
        )
        charts.append({"title": "New account registrations", "series": _series(users, "date_joined", days)})

    provider_scope = m.ProviderProfile.objects.select_related("user")
    if can.can_verify_providers(request):
        doctors = provider_scope.filter(user__role="doctor")
        centers = provider_scope.filter(user__role="center")
        metrics.extend(
            [
                {
                    "label": "Doctors awaiting review",
                    "value": _count(doctors.filter(verification="pending")),
                    "tone": "amber",
                },
                {
                    "label": "Centers awaiting review",
                    "value": _count(centers.filter(verification="pending")),
                    "tone": "amber",
                },
                {
                    "label": "Approved providers",
                    "value": _count(provider_scope.filter(verification="approved")),
                    "tone": "green",
                },
            ]
        )
        approvals = list(provider_scope.filter(verification="pending").order_by("created_at")[:6])
        recent_approvals = list(provider_scope.filter(verification="approved").order_by("-updated_at")[:5])
        charts.append(
            {
                "title": "Provider verification decisions",
                "series": _series(
                    m.AuditEvent.objects.filter(action__startswith="provider.verification."),
                    "created_at",
                    days,
                ),
            }
        )

    if can.can_view_operations(request):
        appointments = m.Appointment.objects.all()
        bookings = m.DiagnosticBooking.objects.all()
        metrics.extend(
            [
                {
                    "label": "Doctor appointments today",
                    "value": _count(appointments.filter(starts_at__date=today)),
                    "tone": "blue",
                },
                {
                    "label": "Appointment requests",
                    "value": _count(appointments.filter(status="requested")),
                    "tone": "amber",
                },
                {
                    "label": "Completed consultations",
                    "value": _count(appointments.filter(status="completed")),
                    "tone": "green",
                },
                {
                    "label": "Cancelled appointments",
                    "value": _count(appointments.filter(status="cancelled")),
                    "tone": "base",
                },
                {
                    "label": "Diagnostic bookings today",
                    "value": _count(bookings.filter(preferred_at__date=today)),
                    "tone": "blue",
                },
                {
                    "label": "Diagnostic requests",
                    "value": _count(bookings.filter(status="requested")),
                    "tone": "amber",
                },
                {
                    "label": "Completed tests",
                    "value": _count(bookings.filter(status="completed")),
                    "tone": "green",
                },
            ]
        )
        queues = m.ServiceQueue.objects.filter(date=today)
        metrics.extend(
            [
                {
                    "label": "Active doctor queues",
                    "value": _count(queues.filter(chamber__isnull=False, paused=False)),
                    "tone": "teal",
                },
                {
                    "label": "Active diagnostic queues",
                    "value": _count(queues.filter(chamber__isnull=True, paused=False)),
                    "tone": "teal",
                },
                {"label": "Paused queues", "value": _count(queues.filter(paused=True)), "tone": "amber"},
            ]
        )
        charts.extend(
            [
                {
                    "title": "Completed consultations",
                    "series": _series(appointments, "updated_at", days, filters={"status": "completed"}),
                },
                {"title": "Diagnostic booking trends", "series": _series(bookings, "created_at", days)},
            ]
        )

    if can.can_moderate_content(request):
        metrics.extend(
            [
                {
                    "label": "Published posts",
                    "value": _count(m.Post.objects.filter(status="published")),
                    "tone": "green",
                },
                {
                    "label": "Pending moderation",
                    "value": _count(m.Post.objects.filter(status="pending")),
                    "tone": "amber",
                },
                {
                    "label": "Unresolved content reports",
                    "value": _count(m.ContentReport.objects.filter(resolved=False, post__isnull=False)),
                    "tone": "danger",
                },
            ]
        )
        flagged = list(
            m.ContentReport.objects.filter(resolved=False, post__isnull=False)
            .select_related("post")
            .order_by("created_at")[:6]
        )

    if can.can_review_conversations(request):
        metrics.append(
            {
                "label": "Unresolved messaging reports",
                "value": _count(m.ContentReport.objects.filter(resolved=False, conversation__isnull=False)),
                "tone": "danger",
            }
        )

    if can.can_manage_ads(request):
        metrics.append(
            {
                "label": "Active advertisements",
                "value": _count(
                    m.Advertisement.objects.filter(active=True, starts_at__lte=now, ends_at__gt=now)
                ),
                "tone": "blue",
            }
        )

    if can.can_review_audit(request):
        activity = list(m.AuditEvent.objects.select_related("actor").order_by("-created_at")[:8])

    context.update(
        {
            "operations_metrics": metrics,
            "operations_charts": charts,
            "provider_approvals": approvals,
            "recent_provider_approvals": recent_approvals,
            "flagged_reports": flagged,
            "admin_activity": activity,
            "chart_range_days": days,
            "dashboard_range_7": request.path + "?range=7",
            "dashboard_range_30": request.path + "?range=30",
            "provider_admin_url": reverse("admin:marketplace_providerprofile_changelist"),
            "reports_admin_url": reverse("admin:marketplace_contentreport_changelist"),
        }
    )
    return context
