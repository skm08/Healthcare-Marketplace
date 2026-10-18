from datetime import date

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Avg, Count, F, Q
from django.db.models.functions import Greatest
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, permissions, serializers, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from . import models as m
from . import schema, services
from . import serializers as s


def own_or_public(user, relation="provider"):
    prefix = relation + "__" if relation else ""
    query = Q(**{prefix + "verification": "approved", prefix + "user__is_active": True})
    if user.is_authenticated:
        query |= Q(**{prefix + "user": user})
    return query


class PublicRead(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.method in permissions.SAFE_METHODS or request.user.is_authenticated


class PatientReviewPermissions(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.method in permissions.SAFE_METHODS or (
            request.user.is_authenticated and request.user.role == "patient"
        )


class ProviderViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = s.ProviderSerializer
    permission_classes = [PublicRead]
    queryset = m.ProviderProfile.objects.select_related("user").all()

    def get_queryset(self):
        qs = self.queryset.filter(own_or_public(self.request.user, ""))
        for key in ["district", "specialty"]:
            if self.request.query_params.get(key):
                qs = qs.filter(**{key + "__icontains": self.request.query_params[key]})
        if self.request.query_params.get("role"):
            qs = qs.filter(user__role=self.request.query_params["role"])
        if self.request.query_params.get("search"):
            term = self.request.query_params["search"]
            qs = qs.filter(
                Q(user__full_name__icontains=term)
                | Q(specialty__icontains=term)
                | Q(chambers__address__icontains=term)
            )
        if self.request.query_params.get("verified") == "true":
            qs = qs.filter(verification="approved")
        if self.request.query_params.get("max_fee"):
            try:
                fee = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0).run_validation(
                    self.request.query_params["max_fee"]
                )
                qs = qs.filter(chambers__fee__lte=fee, chambers__active=True)
            except ValidationError:
                raise ValidationError({"max_fee": "Enter a valid nonnegative amount."}) from None
        if self.request.query_params.get("available_date"):
            try:
                day = date.fromisoformat(self.request.query_params["available_date"])
            except ValueError:
                raise ValidationError({"available_date": "Use YYYY-MM-DD."}) from None
            ids = []
            for provider in qs.filter(verification="approved").distinct():
                if any(
                    services.available_slots(chamber, day)
                    for chamber in provider.chambers.filter(active=True)
                ):
                    ids.append(provider.pk)
            qs = qs.filter(pk__in=ids)
        return qs.distinct().order_by("id")

    @extend_schema(methods=["GET"], responses=s.ProviderSerializer)
    @extend_schema(methods=["PATCH"], request=s.ProviderSerializer, responses=s.ProviderSerializer)
    @action(detail=False, methods=["get", "patch"], permission_classes=[permissions.IsAuthenticated])
    def me(self, request):
        if request.method == "PATCH":
            # Lock and re-read before comparing identity fields. Otherwise a stale
            # form save can overwrite an administrator's concurrent verification.
            with transaction.atomic():
                obj = m.ProviderProfile.objects.select_for_update().get(user=request.user)
                serializer = self.get_serializer(obj, data=request.data, partial=True)
                serializer.is_valid(raise_exception=True)
                changes_identity = any(
                    key in serializer.validated_data and serializer.validated_data[key] != getattr(obj, key)
                    for key in ["bmdc", "qualifications"]
                )
                save_fields = set(serializer.validated_data)
                if changes_identity:
                    obj.verification = "pending"
                    save_fields.add("verification")
                for key, value in serializer.validated_data.items():
                    setattr(obj, key, value)
                obj.save(update_fields=[*save_fields, "updated_at"])
        else:
            obj = services.provider_for(request.user)
        return Response(self.get_serializer(obj).data)

    @extend_schema(request=None, responses=schema.FollowingResponse)
    @action(detail=True, methods=["post"])
    def follow(self, request, pk=None):
        provider = self.get_object()
        if provider.user.role != "doctor" or provider.user_id == request.user.pk:
            raise ValidationError("Only other doctor profiles may be followed.")
        obj, created = m.Follow.objects.get_or_create(provider=provider, user=request.user)
        if not created:
            obj.delete()
        return Response({"following": created})


class ProviderOwnedViewSet(viewsets.ModelViewSet):
    permission_classes = [PublicRead]
    role = "doctor"
    provider_path = "provider"

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset.none()
        qs = self.queryset.filter(own_or_public(self.request.user, self.provider_path))
        provider = self.request.query_params.get("provider")
        if provider and provider.isdigit():
            qs = qs.filter(**{self.provider_path + "_id": provider})
        return qs.order_by("id")

    def get_provider(self, obj):
        return obj.chamber.provider if self.provider_path == "chamber__provider" else obj.provider

    def perform_create(self, serializer):
        provider = services.provider_for(self.request.user, self.role)
        if self.provider_path == "provider":
            serializer.save(provider=provider)
        else:
            serializer.save()

    def perform_update(self, serializer):
        if self.get_provider(serializer.instance).user_id != self.request.user.pk:
            raise PermissionDenied()
        serializer.save()

    def perform_destroy(self, instance):
        if self.get_provider(instance).user_id != self.request.user.pk:
            raise PermissionDenied()
        if hasattr(instance, "active"):
            instance.active = False
            instance.save(update_fields=["active", "updated_at"])
        elif isinstance(instance, m.DiagnosticTest):
            instance.available = False
            instance.save(update_fields=["available", "updated_at"])
        else:
            instance.delete()


class CredentialViewSet(ProviderOwnedViewSet):
    serializer_class = s.CredentialSerializer
    queryset = m.Credential.objects.select_related("provider__user").all()
    permission_classes = [permissions.IsAuthenticated]
    role = None
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset.none()
        if self.request.user.has_perm("marketplace.verify_provider"):
            return self.queryset.order_by("-id")
        return self.queryset.filter(provider__user=self.request.user).order_by("-id")

    def perform_create(self, serializer):
        provider = services.provider_for(self.request.user)
        serializer.save(provider=provider)
        provider.verification = "pending"
        provider.save(update_fields=["verification", "updated_at"])

    @extend_schema(responses={(200, "image/jpeg"): OpenApiTypes.BINARY})
    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        obj = self.get_object()
        services.audit(request.user, "credential.download", obj)
        response = FileResponse(
            obj.file.open("rb"),
            content_type="image/jpeg",
            as_attachment=True,
            filename=f"credential-{obj.pk}.jpg",
        )
        response["Cache-Control"] = "no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class ExperienceViewSet(ProviderOwnedViewSet):
    serializer_class = s.ExperienceSerializer
    queryset = m.Experience.objects.select_related("provider__user").all()


class ChamberViewSet(ProviderOwnedViewSet):
    serializer_class = s.ChamberSerializer
    queryset = m.Chamber.objects.select_related("provider__user").all()

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        provider = services.provider_for(request.user, "doctor")
        m.ProviderProfile.objects.select_for_update().get(pk=provider.pk)
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        provider = services.provider_for(request.user, "doctor")
        m.ProviderProfile.objects.select_for_update().get(pk=provider.pk)
        return super().destroy(request, *args, **kwargs)

    @extend_schema(
        parameters=[OpenApiParameter("date", OpenApiTypes.DATE, required=True)],
        responses=schema.SlotsResponse,
    )
    @action(detail=True, methods=["get"])
    def slots(self, request, pk=None):
        try:
            day = date.fromisoformat(request.query_params.get("date", ""))
        except ValueError:
            raise ValidationError({"date": "Use YYYY-MM-DD."}) from None
        return Response({"slots": services.available_slots(self.get_object(), day)})


class ScheduleViewSet(ProviderOwnedViewSet):
    serializer_class = s.ScheduleSerializer
    queryset = m.Schedule.objects.select_related("chamber__provider__user").all()
    provider_path = "chamber__provider"

    def get_queryset(self):
        qs = super().get_queryset()
        chamber = self.request.query_params.get("chamber")
        return qs.filter(chamber_id=chamber) if chamber and chamber.isdigit() else qs

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        provider = services.provider_for(request.user, "doctor")
        m.ProviderProfile.objects.select_for_update().get(pk=provider.pk)
        return super().create(request, *args, **kwargs)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        provider = services.provider_for(request.user, "doctor")
        m.ProviderProfile.objects.select_for_update().get(pk=provider.pk)
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        provider = services.provider_for(request.user, "doctor")
        m.ProviderProfile.objects.select_for_update().get(pk=provider.pk)
        return super().destroy(request, *args, **kwargs)


class ExceptionViewSet(ScheduleViewSet):
    serializer_class = s.ExceptionSerializer
    queryset = m.ScheduleException.objects.select_related("chamber__provider__user").all()


class AppointmentViewSet(
    mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    serializer_class = s.AppointmentSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = m.Appointment.objects.select_related("provider__user", "patient", "chamber").all()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset.none()
        return self.queryset.filter(
            Q(patient=self.request.user) | Q(provider__user=self.request.user)
        ).order_by("-starts_at")

    def perform_create(self, serializer):
        serializer.instance = services.book_appointment(
            self.request.user, serializer.validated_data["chamber"].pk, serializer.validated_data["starts_at"]
        )

    @extend_schema(request=schema.AppointmentTransitionRequest, responses=s.AppointmentSerializer)
    @action(detail=True, methods=["post"])
    def transition(self, request, pk=None):
        obj = services.transition_appointment(request.user, self.get_object().pk, request.data.get("status"))
        return Response(self.get_serializer(obj).data)

    @extend_schema(request=None, responses=s.QueueEntrySerializer)
    @action(detail=True, methods=["post"])
    def check_in(self, request, pk=None):
        obj = services.check_in(request.user, appointment=self.get_object())
        return Response(s.QueueEntrySerializer(obj).data)


class TestViewSet(ProviderOwnedViewSet):
    serializer_class = s.TestSerializer
    queryset = m.DiagnosticTest.objects.select_related("provider__user").all()
    role = "center"

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("search"):
            term = self.request.query_params["search"]
            qs = qs.filter(Q(name__icontains=term) | Q(category__icontains=term))
        return qs


class DiagnosticBookingViewSet(AppointmentViewSet):
    serializer_class = s.DiagnosticBookingSerializer
    queryset = m.DiagnosticBooking.objects.select_related("test__provider__user", "patient").all()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset.none()
        return self.queryset.filter(
            Q(patient=self.request.user) | Q(test__provider__user=self.request.user)
        ).order_by("-preferred_at")

    def perform_create(self, serializer):
        serializer.instance = services.book_diagnostic(
            self.request.user, serializer.validated_data["test"].pk, serializer.validated_data["preferred_at"]
        )

    @extend_schema(request=schema.DiagnosticTransitionRequest, responses=s.DiagnosticBookingSerializer)
    @action(detail=True, methods=["post"])
    def transition(self, request, pk=None):
        obj = services.transition_diagnostic(request.user, self.get_object().pk, request.data.get("status"))
        return Response(self.get_serializer(obj).data)

    @extend_schema(request=None, responses=s.QueueEntrySerializer)
    @action(detail=True, methods=["post"])
    def check_in(self, request, pk=None):
        obj = services.check_in(request.user, booking=self.get_object())
        return Response(s.QueueEntrySerializer(obj).data)


class QueueViewSet(
    mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    serializer_class = s.QueueSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = m.ServiceQueue.objects.select_related("provider__user", "chamber").all()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset.none()
        return (
            self.queryset.filter(Q(provider__user=self.request.user) | Q(entries__patient=self.request.user))
            .distinct()
            .order_by("-date", "-id")
        )

    def perform_create(self, serializer):
        provider = services.provider_for(self.request.user)
        data = serializer.validated_data
        chamber = data.get("chamber")
        key = f"{provider.pk}:{chamber.pk if chamber else 0}:{data['date']}:{data.get('category', '')}"
        serializer.instance, _ = m.ServiceQueue.objects.get_or_create(
            key=key, defaults={**data, "provider": provider}
        )

    @extend_schema(request=schema.QueueEntryRequest, responses=s.QueueEntrySerializer)
    @action(detail=True, methods=["post"])
    def entry(self, request, pk=None):
        queue = self.get_object()
        if queue.provider.user_id != request.user.pk:
            raise PermissionDenied()
        appointment = (
            get_object_or_404(m.Appointment, pk=request.data["appointment"], provider=queue.provider)
            if request.data.get("appointment")
            else None
        )
        booking = (
            get_object_or_404(
                m.DiagnosticBooking, pk=request.data["diagnostic_booking"], test__provider=queue.provider
            )
            if request.data.get("diagnostic_booking")
            else None
        )
        if appointment and booking:
            raise ValidationError("Choose one booking type.")
        label = request.data.get("walk_in_label", "")
        if not isinstance(label, str) or len(label) > 50:
            raise ValidationError("Walk-in label must be at most 50 characters.")
        entry = services.check_in(
            request.user, appointment=appointment, booking=booking, queue=queue, walk_in_label=label
        )
        return Response(s.QueueEntrySerializer(entry).data)

    @extend_schema(request=schema.QueueChangeRequest, responses=s.QueueEntrySerializer)
    @action(detail=True, methods=["post"])
    def change(self, request, pk=None):
        queue = self.get_object()
        entry = get_object_or_404(m.QueueEntry, queue=queue, pk=request.data.get("entry"))
        result = services.queue_change(request.user, queue.pk, entry.pk, request.data.get("status"))
        return Response(s.QueueEntrySerializer(result).data)

    @extend_schema(request=schema.PauseRequest, responses=s.QueueSerializer)
    @action(detail=True, methods=["post"])
    def pause(self, request, pk=None):
        obj = self.get_object()
        if obj.provider.user_id != request.user.pk:
            raise PermissionDenied()
        paused = serializers.BooleanField().run_validation(request.data.get("paused"))
        with transaction.atomic():
            obj = m.ServiceQueue.objects.select_for_update().get(pk=obj.pk)
            obj.paused = paused
            obj.save(update_fields=["paused", "updated_at"])
        return Response(self.get_serializer(obj).data)

    @extend_schema(
        parameters=[OpenApiParameter("entry", OpenApiTypes.INT, required=True)],
        responses=schema.QueueEstimateResponse,
    )
    @action(detail=True, methods=["get"])
    def estimate(self, request, pk=None):
        queue = self.get_object()
        entries = queue.entries.all()
        if queue.provider.user_id != request.user.pk:
            entries = entries.filter(patient=request.user)
        entry = get_object_or_404(entries, pk=request.query_params.get("entry"))
        return Response(services.estimate_wait(queue, entry))


class ConversationViewSet(
    mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    serializer_class = s.ConversationSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = m.Conversation.objects.select_related("first", "second").all()
    throttle_classes = [ScopedRateThrottle]

    def get_throttles(self):
        self.throttle_scope = (
            "conversations"
            if self.action == "create"
            else "messages"
            if self.request.method == "POST"
            else "user"
        )
        return super().get_throttles()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset.none()
        return self.queryset.filter(services.participant_filter(self.request.user)).order_by("-updated_at")

    def perform_create(self, serializer):
        user = self.request.user
        other = get_object_or_404(get_user_model(), pk=serializer.validated_data["recipient"], is_active=True)
        if (
            other.pk == user.pk
            or user.role == other.role
            or {user.role, other.role}
            not in [{"patient", "doctor"}, {"patient", "center"}, {"doctor", "center"}]
        ):
            raise ValidationError("This account pair cannot start a conversation.")
        for person in [user, other]:
            if person.role in ["doctor", "center"]:
                services.approved(services.provider_for(person))
        first, second = sorted([user.pk, other.pk])
        serializer.instance, _ = m.Conversation.objects.get_or_create(first_id=first, second_id=second)

    @extend_schema(
        methods=["GET"],
        parameters=[
            OpenApiParameter(
                "after",
                OpenApiTypes.INT,
                description="Return message IDs greater than this cursor; defaults to zero.",
            ),
            OpenApiParameter("page", OpenApiTypes.INT),
        ],
        responses=schema.MessagePageResponse,
    )
    @extend_schema(methods=["POST"], request=s.MessageSerializer, responses={201: s.MessageSerializer})
    @action(detail=True, methods=["get", "post"])
    def messages(self, request, pk=None):
        conversation = self.get_object()
        if request.method == "POST":
            for person in [conversation.first, conversation.second]:
                if not person.is_active:
                    raise PermissionDenied("This conversation is unavailable.")
                if person.role in ["doctor", "center"]:
                    services.approved(services.provider_for(person))
            serializer = s.MessageSerializer(data=request.data, context=self.get_serializer_context())
            serializer.is_valid(raise_exception=True)
            serializer.save(conversation=conversation, sender=request.user)
            conversation.save(update_fields=["updated_at"])
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        qs = conversation.messages.select_related("sender").order_by("id")
        after = request.query_params.get("after", "0")
        if not after.isdigit():
            raise ValidationError({"after": "Enter a nonnegative message ID."})
        qs = qs.filter(pk__gt=int(after))
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(
            s.MessageSerializer(page, many=True, context=self.get_serializer_context()).data
        )

    @extend_schema(
        parameters=[OpenApiParameter("message", OpenApiTypes.INT, required=True)],
        responses={(200, "image/jpeg"): OpenApiTypes.BINARY},
    )
    @action(detail=True, methods=["get"])
    def image(self, request, pk=None):
        conversation = self.get_object()
        message = get_object_or_404(conversation.messages, pk=request.query_params.get("message"))
        if not message.image:
            raise ValidationError("This message has no image.")
        response = FileResponse(message.image.open("rb"), content_type="image/jpeg")
        response["Cache-Control"] = "no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response

    @extend_schema(
        request=schema.ReadRequest,
        responses=schema.ReadResponse,
        description="Advance the participant's read cursor through a received message ID. Unfetched later messages remain unread.",
    )
    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        obj = self.get_object()
        data = schema.ReadRequest(data=request.data)
        data.is_valid(raise_exception=True)
        through = data.validated_data["through"]
        if not obj.messages.filter(pk=through).exclude(sender=request.user).exists():
            raise ValidationError({"through": "Select a message received in this conversation."})
        field = "first_read_message_id" if obj.first_id == request.user.pk else "second_read_message_id"
        m.Conversation.objects.filter(pk=obj.pk).update(
            **{field: Greatest(F(field), through), "updated_at": timezone.now()}
        )
        return Response({"read": True, "through": through})

    @extend_schema(request=schema.ReportRequest, responses={201: schema.ReportResponse})
    @action(detail=True, methods=["post"])
    def report(self, request, pk=None):
        reason = serializers.CharField(max_length=2000).run_validation(request.data.get("reason"))
        m.ContentReport.objects.create(reporter=request.user, conversation=self.get_object(), reason=reason)
        return Response({"reported": True}, status=201)


class MedicalRecordViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = s.MedicalRecordSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = m.MedicalRecord.objects.select_related(
        "appointment__provider__user", "appointment__patient"
    ).all()
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset.none()
        user = self.request.user
        if user.role == "patient":
            return self.queryset.filter(appointment__patient=user).order_by("-created_at")
        if user.role == "doctor":
            return self.queryset.filter(
                appointment__provider__user=user, appointment__provider__verification="approved"
            ).order_by("-created_at")
        return self.queryset.none()

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        for data in response.data["results"]:
            m.AuditEvent.objects.create(
                actor=request.user, action="record.read", object_type="medicalrecord", object_id=data["id"]
            )
        response["Cache-Control"] = "no-store"
        return response

    def retrieve(self, request, *args, **kwargs):
        obj = self.get_object()
        services.audit(request.user, "record.read", obj)
        response = Response(self.get_serializer(obj).data)
        response["Cache-Control"] = "no-store"
        return response

    @extend_schema(responses=schema.RecordRevisionResponse(many=True))
    @action(detail=True, methods=["get"], pagination_class=None)
    def revisions(self, request, pk=None):
        obj = self.get_object()
        services.audit(request.user, "record.revisions.read", obj)
        return Response(
            list(obj.revisions.values("id", "previous", "reason", "created_at").order_by("id")),
            headers={"Cache-Control": "no-store"},
        )


class PostViewSet(viewsets.ModelViewSet):
    serializer_class = s.PostSerializer
    permission_classes = [PublicRead]
    queryset = m.Post.objects.select_related("author").all()
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "content"

    def get_queryset(self):
        query = Q(status="published", author__is_active=True)
        if self.request.user.is_authenticated:
            query |= Q(author=self.request.user) & ~Q(status="removed")
        qs = self.queryset.filter(query)
        author = self.request.query_params.get("author")
        return (qs.filter(author_id=author) if author and author.isdigit() else qs).order_by("-created_at")

    def perform_create(self, serializer):
        if self.request.user.role not in ["patient", "doctor"]:
            raise PermissionDenied("Only patients and doctors may publish posts.")
        serializer.save(author=self.request.user)

    def perform_update(self, serializer):
        if serializer.instance.author_id != self.request.user.pk:
            raise PermissionDenied()
        serializer.save(status="pending")

    def perform_destroy(self, instance):
        if instance.author_id != self.request.user.pk:
            raise PermissionDenied()
        instance.status = "removed"
        instance.save(update_fields=["status", "updated_at"])

    def social_post(self):
        post = self.get_object()
        if post.author.role != "doctor" or post.status != "published":
            raise ValidationError("Reactions and comments are available only on published doctor posts.")
        return post

    @extend_schema(request=None, responses=schema.ReactionResponse)
    @action(detail=True, methods=["post"])
    def react(self, request, pk=None):
        post = self.social_post()
        reaction, created = m.Reaction.objects.get_or_create(post=post, user=request.user)
        if not created:
            reaction.delete()
        return Response({"liked": created, "reaction_count": post.reactions.count()})

    @extend_schema(
        methods=["GET"],
        parameters=[OpenApiParameter("page", OpenApiTypes.INT)],
        responses=schema.CommentPageResponse,
    )
    @extend_schema(methods=["POST"], request=s.CommentSerializer, responses={201: s.CommentSerializer})
    @action(detail=True, methods=["get", "post"])
    def comments(self, request, pk=None):
        post = self.social_post()
        if request.method == "POST":
            serializer = s.CommentSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save(post=post, author=request.user)
            return Response(serializer.data, status=201)
        qs = post.comments.filter(published=True).order_by("created_at")
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(s.CommentSerializer(page, many=True).data)

    @extend_schema(request=schema.ReportRequest, responses={201: schema.ReportResponse})
    @action(detail=True, methods=["post"])
    def report(self, request, pk=None):
        reason = serializers.CharField(max_length=2000).run_validation(request.data.get("reason"))
        m.ContentReport.objects.create(reporter=request.user, post=self.get_object(), reason=reason)
        return Response({"reported": True}, status=201)


class ReviewViewSet(
    mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    serializer_class = s.ReviewSerializer
    permission_classes = [PublicRead]
    queryset = m.Review.objects.select_related("appointment__provider", "appointment__patient").all()

    def get_queryset(self):
        query = Q(status="published")
        if self.request.user.is_authenticated:
            query |= Q(appointment__patient=self.request.user)
        qs = self.queryset.filter(query)
        provider = self.request.query_params.get("provider")
        return (
            qs.filter(appointment__provider_id=provider) if provider and provider.isdigit() else qs
        ).order_by("-created_at")


class DiagnosticReviewViewSet(
    mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    serializer_class = s.DiagnosticReviewSerializer
    permission_classes = [PatientReviewPermissions]
    queryset = m.DiagnosticReview.objects.select_related("booking__test__provider__user", "booking__patient")

    def get_queryset(self):
        query = Q(
            status="published",
            booking__test__provider__verification="approved",
            booking__test__provider__user__is_active=True,
        )
        if self.request.user.is_authenticated:
            query |= Q(booking__patient=self.request.user)
        qs = self.queryset.filter(query)
        center = self.request.query_params.get("center")
        booking = self.request.query_params.get("booking")
        if center and center.isdigit():
            qs = qs.filter(booking__test__provider_id=center)
        if booking and booking.isdigit() and self.request.user.is_authenticated:
            qs = qs.filter(booking_id=booking, booking__patient=self.request.user)
        return qs.order_by("-created_at")

    def perform_create(self, serializer):
        if self.request.user.role != "patient":
            raise PermissionDenied("Only patients may submit diagnostic-center reviews.")
        with transaction.atomic():
            booking = (
                m.DiagnosticBooking.objects.select_for_update()
                .select_related("test__provider")
                .get(pk=serializer.validated_data["booking"].pk)
            )
            if booking.patient_id != self.request.user.pk or booking.status != "completed":
                raise ValidationError({"booking": "Only your completed diagnostic bookings are eligible."})
            if m.DiagnosticReview.objects.filter(booking=booking).exists():
                raise ValidationError({"booking": "This completed booking has already been reviewed."})
            serializer.save(booking=booking)


class AdvertisementViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = s.AdvertisementSerializer
    permission_classes = [permissions.AllowAny]
    queryset = m.Advertisement.objects.all()

    def get_queryset(self):
        now = timezone.now()
        qs = self.queryset.filter(active=True, starts_at__lte=now, ends_at__gt=now)
        placement = self.request.query_params.get("placement")
        return (qs.filter(placement=placement) if placement else qs).order_by("id")


@extend_schema(responses=schema.DashboardResponse)
@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def dashboard(request):
    user = request.user
    appointments = (
        m.Appointment.objects.filter(patient=user)
        if user.role == "patient"
        else m.Appointment.objects.filter(provider__user=user)
    )
    bookings = (
        m.DiagnosticBooking.objects.filter(patient=user)
        if user.role == "patient"
        else m.DiagnosticBooking.objects.filter(test__provider__user=user)
    )
    unread = 0
    for conversation in m.Conversation.objects.filter(services.participant_filter(user)):
        cursor = (
            conversation.first_read_message_id
            if conversation.first_id == user.pk
            else conversation.second_read_message_id
        )
        messages = conversation.messages.exclude(sender=user)
        unread += messages.filter(pk__gt=cursor).count()
    response = {
        "appointments": dict(appointments.values_list("status").annotate(total=Count("id"))),
        "diagnostic_bookings": dict(bookings.values_list("status").annotate(total=Count("id"))),
        "completed_consultations": appointments.filter(status="completed").count(),
        "unique_patients": appointments.filter(status="completed").values("patient_id").distinct().count(),
        "completed_tests": bookings.filter(status="completed").count(),
        "upcoming_appointments": appointments.filter(
            status="confirmed", starts_at__gte=timezone.now()
        ).count(),
        "active_chambers": m.Chamber.objects.filter(provider__user=user, active=True).count(),
        "active_tests": m.DiagnosticTest.objects.filter(provider__user=user, available=True).count(),
        "post_count": m.Post.objects.filter(author=user, status="published").count(),
        "unread_messages": unread,
        "average_rating": m.Review.objects.filter(
            appointment__provider__user=user, status="published"
        ).aggregate(value=Avg("rating"))["value"],
        "waiting": m.QueueEntry.objects.filter(
            Q(patient=user) | Q(queue__provider__user=user), status="waiting"
        ).count(),
    }
    return Response(response)
