"""Explicit schemas for action payloads; domain validation remains in the services.

These declarations document action payloads and are also used where an action
needs explicit validation before domain services run.
"""

from rest_framework import serializers

from .serializers import CLINICAL_FIELDS, CommentSerializer, MessageSerializer


class AppointmentTransitionRequest(serializers.Serializer):
    status = serializers.ChoiceField(choices=["confirmed", "rejected", "cancelled", "completed", "no_show"])


class DiagnosticTransitionRequest(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=[
            "confirmed",
            "rejected",
            "cancelled",
            "checked_in",
            "sample_collected",
            "in_service",
            "completed",
            "no_show",
        ]
    )


class QueueEntryRequest(serializers.Serializer):
    appointment = serializers.IntegerField(required=False)
    diagnostic_booking = serializers.IntegerField(required=False)
    walk_in_label = serializers.CharField(required=False, max_length=50)


class QueueChangeRequest(serializers.Serializer):
    entry = serializers.IntegerField()
    status = serializers.ChoiceField(choices=["waiting", "in_service", "completed", "skipped", "no_show"])


class PauseRequest(serializers.Serializer):
    paused = serializers.BooleanField()


class QueueEstimateResponse(serializers.Serializer):
    serial = serializers.IntegerField()
    current_serving = serializers.ListField(child=serializers.IntegerField())
    ahead = serializers.IntegerField()
    estimated_minutes = serializers.IntegerField(allow_null=True)
    status = serializers.CharField()
    paused = serializers.BooleanField()
    updated_at = serializers.DateTimeField()
    label = serializers.CharField()
    unavailable_reason = serializers.CharField(allow_null=True)


class SlotResponse(serializers.Serializer):
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()


class SlotsResponse(serializers.Serializer):
    slots = SlotResponse(many=True)


class FollowingResponse(serializers.Serializer):
    following = serializers.BooleanField()


class ReactionResponse(serializers.Serializer):
    liked = serializers.BooleanField()
    reaction_count = serializers.IntegerField()


class ReportRequest(serializers.Serializer):
    reason = serializers.CharField(max_length=2000)


class ReportResponse(serializers.Serializer):
    reported = serializers.BooleanField()


class ReadResponse(serializers.Serializer):
    read = serializers.BooleanField()
    through = serializers.IntegerField()


class ReadRequest(serializers.Serializer):
    through = serializers.IntegerField(min_value=1)


class MessagePageResponse(serializers.Serializer):
    count = serializers.IntegerField()
    next = serializers.URLField(allow_null=True)
    previous = serializers.URLField(allow_null=True)
    results = MessageSerializer(many=True)


class CommentPageResponse(serializers.Serializer):
    count = serializers.IntegerField()
    next = serializers.URLField(allow_null=True)
    previous = serializers.URLField(allow_null=True)
    results = CommentSerializer(many=True)


class ClinicalSnapshotResponse(serializers.Serializer):
    summary = serializers.CharField()
    findings = serializers.CharField(allow_blank=True)
    diagnosis = serializers.CharField(allow_blank=True)
    treatment = serializers.CharField(allow_blank=True)
    prescription_notes = serializers.CharField(allow_blank=True)
    follow_up = serializers.CharField(allow_blank=True)


class RecordRevisionResponse(serializers.Serializer):
    id = serializers.IntegerField()
    previous = ClinicalSnapshotResponse()
    reason = serializers.CharField()
    created_at = serializers.DateTimeField()


class DashboardResponse(serializers.Serializer):
    appointments = serializers.DictField(child=serializers.IntegerField())
    diagnostic_bookings = serializers.DictField(child=serializers.IntegerField())
    completed_consultations = serializers.IntegerField()
    unique_patients = serializers.IntegerField()
    completed_tests = serializers.IntegerField()
    upcoming_appointments = serializers.IntegerField()
    active_chambers = serializers.IntegerField()
    active_tests = serializers.IntegerField()
    post_count = serializers.IntegerField()
    unread_messages = serializers.IntegerField()
    average_rating = serializers.FloatField(allow_null=True)
    waiting = serializers.IntegerField()


assert set(ClinicalSnapshotResponse().fields) == set(CLINICAL_FIELDS)
