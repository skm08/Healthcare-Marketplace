from datetime import datetime, time, timedelta
from decimal import Decimal
from io import BytesIO

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from PIL import Image

from apps.marketplace import models as m
from apps.marketplace.services import DHAKA


class Command(BaseCommand):
    help = "Create explicitly fictional local demo data. Refuses production mode."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo data is forbidden unless DEBUG=True.")
        people = {}
        for role, name in [
            ("patient", "Fictional Patient Amina"),
            ("doctor", "Dr. Fictional Farhan"),
            ("center", "Fictional Dhaka Diagnostics"),
        ]:
            user, created = get_user_model().objects.get_or_create(
                email=f"{role}@demo.example",
                defaults={
                    "username": f"{role}@demo.example",
                    "full_name": name,
                    "role": role,
                    "district": "Dhaka",
                    "email_verified": True,
                },
            )
            if created:
                user.set_password("DemoOnly!Change2026")
                user.save()
            people[role] = user
        doctor, _ = m.ProviderProfile.objects.get_or_create(
            user=people["doctor"],
            defaults={
                "verification": "approved",
                "specialty": "General Medicine",
                "title": "Fictional demonstration physician",
                "bmdc": "FICTIONAL-DEMO-NOT-A-LICENSE",
                "biography": "Demonstration account only. Not a real healthcare professional.",
                "qualifications": "Fictional demonstration qualifications",
                "district": "Dhaka",
                "address": "Fictional Road 10, Dhaka",
                "languages": "Bangla, English",
            },
        )
        center, _ = m.ProviderProfile.objects.get_or_create(
            user=people["center"],
            defaults={
                "verification": "approved",
                "biography": "Fictional center for software demonstration only.",
                "district": "Dhaka",
                "address": "Fictional Road 20, Dhaka",
            },
        )
        chamber, _ = m.Chamber.objects.get_or_create(
            provider=doctor,
            name="Fictional Dhanmondi Chamber",
            defaults={
                "address": "Fictional Road 10, Dhanmondi",
                "district": "Dhaka",
                "fee": Decimal("700.00"),
                "duration_minutes": 15,
            },
        )
        for weekday in range(7):
            m.Schedule.objects.get_or_create(
                chamber=chamber, weekday=weekday, start_time=time(9), end_time=time(20)
            )
        m.Experience.objects.get_or_create(
            provider=doctor,
            institution="Fictional Teaching Clinic",
            designation="Demonstration consultant",
            start_date="2020-01-01",
            defaults={"current": True},
        )
        test, _ = m.DiagnosticTest.objects.get_or_create(
            provider=center,
            name="Complete Blood Count (Demo)",
            defaults={
                "category": "Hematology",
                "price": Decimal("450.00"),
                "turnaround_hours": 24,
                "description": "Fictional catalog entry.",
                "requires_sample": True,
                "preparation": "Follow instructions provided by your clinician.",
            },
        )
        now = timezone.now()
        day = now.astimezone(DHAKA).date()
        tomorrow = datetime.combine(day + timedelta(days=1), time(10), DHAKA)
        upcoming, _ = m.Appointment.objects.get_or_create(
            patient=people["patient"],
            provider=doctor,
            chamber=chamber,
            starts_at=tomorrow,
            defaults={
                "ends_at": tomorrow + timedelta(minutes=15),
                "status": "confirmed",
                "fee": chamber.fee,
                "expires_at": tomorrow,
            },
        )
        if upcoming.status in ["requested", "confirmed"]:
            m.Reservation.objects.get_or_create(
                appointment=upcoming,
                defaults={"provider": doctor, "starts_at": upcoming.starts_at, "ends_at": upcoming.ends_at},
            )
        past = datetime.combine(day - timedelta(days=1), time(10), DHAKA)
        completed, _ = m.Appointment.objects.get_or_create(
            patient=people["patient"],
            provider=doctor,
            chamber=chamber,
            starts_at=past,
            defaults={
                "ends_at": past + timedelta(minutes=15),
                "status": "completed",
                "fee": chamber.fee,
                "expires_at": past,
            },
        )
        m.MedicalRecord.objects.get_or_create(
            appointment=completed,
            defaults={
                "summary": "Fictional demonstration consultation. This is not medical advice.",
                "findings": "No real patient information.",
            },
        )
        m.Review.objects.get_or_create(
            appointment=completed,
            defaults={"rating": 4, "text": "Fictional review showing the interface.", "status": "published"},
        )
        booking, _ = m.DiagnosticBooking.objects.get_or_create(
            patient=people["patient"],
            test=test,
            preferred_at=tomorrow,
            defaults={
                "price": test.price,
                "turnaround_hours": test.turnaround_hours,
                "requires_sample": True,
                "status": "confirmed",
            },
        )
        queue, _ = m.ServiceQueue.objects.get_or_create(
            key=f"{doctor.pk}:{chamber.pk}:{day}:",
            defaults={"provider": doctor, "chamber": chamber, "date": day, "next_serial": 2},
        )
        m.QueueEntry.objects.get_or_create(
            queue=queue, serial=1, defaults={"patient": people["patient"], "status": "waiting"}
        )
        first, second = sorted([people["patient"].pk, people["doctor"].pk])
        conversation, _ = m.Conversation.objects.get_or_create(first_id=first, second_id=second)
        m.Message.objects.get_or_create(
            conversation=conversation,
            sender=people["patient"],
            text="This fictional message demonstrates healthcare coordination.",
        )
        for role in ["patient", "doctor"]:
            m.Post.objects.get_or_create(
                author=people[role],
                text=f"Welcome to our fictional {role} demonstration. Public posts are not personal medical advice.",
                defaults={"status": "published"},
            )
        if not m.Advertisement.objects.filter(title="Fictional community sponsor").exists():
            output = BytesIO()
            Image.new("RGB", (900, 260), "#e0f2ef").save(output, "JPEG")
            m.Advertisement.objects.create(
                title="Fictional community sponsor",
                description="Sponsored demonstration placement.",
                image=ContentFile(output.getvalue(), name="demo.jpg"),
                destination_url="https://example.com",
                placement="homepage",
                starts_at=now - timedelta(days=1),
                ends_at=now + timedelta(days=365),
            )
        self.stdout.write(
            self.style.SUCCESS(
                "Fictional demo ready. patient@demo.example / doctor@demo.example / center@demo.example — password: DemoOnly!Change2026 (new accounts only)."
            )
        )
