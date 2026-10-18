from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
for route, view, basename in [
    ("providers", views.ProviderViewSet, "provider"),
    ("credentials", views.CredentialViewSet, "credential"),
    ("experiences", views.ExperienceViewSet, "experience"),
    ("chambers", views.ChamberViewSet, "chamber"),
    ("schedules", views.ScheduleViewSet, "schedule"),
    ("exceptions", views.ExceptionViewSet, "exception"),
    ("appointments", views.AppointmentViewSet, "appointment"),
    ("tests", views.TestViewSet, "test"),
    ("diagnostic-bookings", views.DiagnosticBookingViewSet, "diagnostic-booking"),
    ("queues", views.QueueViewSet, "queue"),
    ("conversations", views.ConversationViewSet, "conversation"),
    ("records", views.MedicalRecordViewSet, "record"),
    ("posts", views.PostViewSet, "post"),
    ("reviews", views.ReviewViewSet, "review"),
    ("diagnostic-reviews", views.DiagnosticReviewViewSet, "diagnostic-review"),
    ("advertisements", views.AdvertisementViewSet, "advertisement"),
]:
    router.register(route, view, basename=basename)

urlpatterns = [path("dashboard/", views.dashboard), *router.urls]
