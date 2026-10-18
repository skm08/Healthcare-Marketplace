"""Populate a repeatable, entirely fictional local marketplace demonstration."""

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from io import BytesIO

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageDraw

from apps.marketplace import models as m
from apps.marketplace.services import DHAKA

DISTRICTS = [
    "Dhaka",
    "Chattogram",
    "Rajshahi",
    "Khulna",
    "Sylhet",
    "Barishal",
    "Rangpur",
    "Cumilla",
    "Mymensingh",
    "Narayanganj",
]
SPECIALTIES = [
    "Family Medicine",
    "Cardiology",
    "Dermatology",
    "Pediatrics",
    "Orthopedics",
    "Gynecology",
    "Neurology",
    "ENT",
    "Ophthalmology",
    "Internal Medicine",
]
FIRST_NAMES = [
    "Amina",
    "Farhan",
    "Nusrat",
    "Tanvir",
    "Mehjabin",
    "Sabbir",
    "Sadia",
    "Imran",
    "Raisa",
    "Arif",
    "Maliha",
    "Hasan",
    "Jannat",
    "Rafi",
    "Sumaiya",
    "Nayeem",
    "Tania",
    "Shakib",
    "Faria",
    "Mahmud",
]
LAST_NAMES = [
    "Rahman",
    "Ahmed",
    "Hossain",
    "Islam",
    "Chowdhury",
    "Akter",
    "Karim",
    "Uddin",
    "Sultana",
    "Kabir",
    "Begum",
    "Khan",
    "Das",
    "Miah",
    "Alam",
    "Jahan",
    "Roy",
    "Haque",
    "Nahar",
    "Sarker",
]


def demo_image(label: str, color: str) -> ContentFile:
    """Create a neutral initials avatar so demo profiles have complete images without fake portraits."""
    output = BytesIO()
    image = Image.new("RGB", (320, 320), color)
    draw = ImageDraw.Draw(image)
    initials = "".join(part[0] for part in label.split()[:2]).upper()
    draw.text((115, 125), initials or "D", fill="white", anchor="mm", stroke_width=0)
    image.save(output, "JPEG", quality=82)
    return ContentFile(output.getvalue(), name="demo-avatar.jpg")


class Command(BaseCommand):
    help = "Create fictional local demo data (20 patients, 10 doctors, 10 centers). Refuses production mode."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo data is forbidden unless DEBUG=True.")

        User = get_user_model()
        patients = []
        doctors = []
        centers = []
        demo_password = "DemoOnly!Change2026"

        # Retain the familiar patient@demo.example account as the first of exactly 20 patients.
        for index in range(20):
            email = "patient@demo.example" if index == 0 else f"patient{index + 1:02d}@demo.example"
            full_name = f"{FIRST_NAMES[index]} {LAST_NAMES[index]} (Demo)"
            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    "username": email,
                    "full_name": full_name,
                    "role": "patient",
                    "email_verified": True,
                },
            )
            if user.role != "patient":
                raise CommandError(f"{email} exists with a different role; refusing to alter it.")
            user.full_name = full_name
            user.phone = f"+880170000{index + 1:04d}"
            user.district = DISTRICTS[index % len(DISTRICTS)]
            user.address = f"Fictional House {index + 1}, Demo Road, {user.district}"
            user.date_of_birth = date(1985 + index % 20, 1 + index % 12, 1 + index % 27)
            user.gender = ["female", "male", "undisclosed"][index % 3]
            user.email_verified = True
            if created:
                user.set_password(demo_password)
            if not user.avatar:
                user.avatar.save(f"patient-{index + 1}.jpg", demo_image(full_name, "#168c83"), save=False)
            user.save()
            patients.append(user)

        for index in range(10):
            email = "doctor@demo.example" if index == 0 else f"doctor{index + 1:02d}@demo.example"
            full_name = f"Dr. {FIRST_NAMES[index]} {LAST_NAMES[index]} (Demo)"
            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    "username": email,
                    "full_name": full_name,
                    "role": "doctor",
                    "email_verified": True,
                },
            )
            if user.role != "doctor":
                raise CommandError(f"{email} exists with a different role; refusing to alter it.")
            user.full_name = full_name
            user.phone = f"+880180000{index + 1:04d}"
            user.district = DISTRICTS[index]
            user.address = f"Fictional Doctor Address {index + 1}, {user.district}"
            user.email_verified = True
            if created:
                user.set_password(demo_password)
            if not user.avatar:
                user.avatar.save(f"doctor-{index + 1}.jpg", demo_image(full_name, "#3264a8"), save=False)
            user.save()
            profile, _ = m.ProviderProfile.objects.get_or_create(user=user)
            profile.verification = (
                "approved"  # Fictional approval is only for local interface demonstrations.
            )
            profile.title = f"Fictional {SPECIALTIES[index]} Consultant"
            profile.specialty = SPECIALTIES[index]
            profile.bmdc = f"DEMO-NOT-REAL-{index + 1:03d}"
            profile.biography = f"Fictional demonstration profile for {SPECIALTIES[index]}. Not a real clinician; do not use for care."
            profile.qualifications = "Fictional demonstration qualification (not a real credential)"
            profile.languages = "Bangla, English"
            profile.district = DISTRICTS[index]
            profile.address = f"Fictional Doctor Address {index + 1}, {DISTRICTS[index]}"
            profile.phone = user.phone
            profile.save()
            if not profile.avatar:
                profile.avatar.save(
                    f"doctor-profile-{index + 1}.jpg", demo_image(full_name, "#3264a8"), save=True
                )
            chamber, _ = m.Chamber.objects.get_or_create(
                provider=profile,
                name=f"Fictional {DISTRICTS[index]} {SPECIALTIES[index]} Chamber",
                defaults={
                    "address": f"Demo Medical Plaza, Road {index + 1}, {DISTRICTS[index]}",
                    "district": DISTRICTS[index],
                    "phone": user.phone,
                    "fee": Decimal(500 + index * 100),
                    "duration_minutes": 15,
                },
            )
            for weekday in range(7):
                m.Schedule.objects.get_or_create(
                    chamber=chamber,
                    weekday=weekday,
                    defaults={"start_time": time(9), "end_time": time(17), "active": True},
                )
            m.Experience.objects.get_or_create(
                provider=profile,
                institution=f"Fictional {DISTRICTS[index]} Teaching Clinic",
                designation=f"Demo {SPECIALTIES[index]} Consultant",
                start_date=date(2018 + index % 5, 1, 1),
                defaults={"current": True, "description": "Fictional demonstration history."},
            )
            doctors.append((user, profile, chamber))

        test_catalog = [
            ("Complete Blood Count", "Hematology", 450, True),
            ("Fasting Blood Glucose", "Biochemistry", 250, True),
            ("Lipid Profile", "Biochemistry", 900, True),
            ("Chest X-Ray", "Radiology", 700, False),
        ]
        for index in range(10):
            email = "center@demo.example" if index == 0 else f"center{index + 1:02d}@demo.example"
            name = f"Fictional {DISTRICTS[index]} Diagnostic Center {index + 1}"
            user, created = User.objects.get_or_create(
                email=email,
                defaults={"username": email, "full_name": name, "role": "center", "email_verified": True},
            )
            if user.role != "center":
                raise CommandError(f"{email} exists with a different role; refusing to alter it.")
            user.full_name = name
            user.phone = f"+880190000{index + 1:04d}"
            user.district = DISTRICTS[index]
            user.address = f"Fictional Center Address {index + 1}, {DISTRICTS[index]}"
            user.email_verified = True
            if created:
                user.set_password(demo_password)
            if not user.avatar:
                user.avatar.save(f"center-{index + 1}.jpg", demo_image(name, "#8552a1"), save=False)
            user.save()
            profile, _ = m.ProviderProfile.objects.get_or_create(user=user)
            profile.verification = (
                "approved"  # Fictional approval is only for local interface demonstrations.
            )
            profile.title = "Fictional Diagnostic Center"
            profile.specialty = "Diagnostic Services"
            profile.bmdc = ""  # Centers are not clinicians.
            profile.biography = (
                f"Fictional demonstration diagnostic center in {DISTRICTS[index]}. Not a real facility."
            )
            profile.qualifications = ""
            profile.languages = "Bangla, English"
            profile.district = DISTRICTS[index]
            profile.address = user.address
            profile.phone = user.phone
            profile.save()
            if not profile.avatar:
                profile.avatar.save(f"center-profile-{index + 1}.jpg", demo_image(name, "#8552a1"), save=True)
            for test_index, (test_name, category, price, requires_sample) in enumerate(test_catalog):
                m.DiagnosticTest.objects.get_or_create(
                    provider=profile,
                    name=f"{test_name} (Demo)",
                    defaults={
                        "category": category,
                        "price": Decimal(price + index * 10),
                        "turnaround_hours": [12, 6, 24, 8][test_index],
                        "description": f"Fictional {test_name.lower()} service listing for software demonstration.",
                        "requires_sample": requires_sample,
                        "preparation": "Fictional demo instructions. Follow your clinician's real instructions.",
                    },
                )
            centers.append((user, profile))

        review_day = timezone.now().astimezone(DHAKA).date() - timedelta(days=45)
        for center_index, (_center_user, profile) in enumerate(centers):
            tests = list(m.DiagnosticTest.objects.filter(provider=profile, available=True).order_by("id"))
            for review_index in range(2):
                test = tests[review_index % len(tests)]
                patient = patients[(center_index * 2 + review_index) % len(patients)]
                preferred_at = datetime.combine(
                    review_day - timedelta(days=center_index * 2 + review_index),
                    time(9 + review_index),
                    DHAKA,
                )
                booking, _ = m.DiagnosticBooking.objects.get_or_create(
                    patient=patient,
                    test=test,
                    preferred_at=preferred_at,
                    defaults={
                        "price": test.price,
                        "turnaround_hours": test.turnaround_hours,
                        "requires_sample": test.requires_sample,
                        "status": "completed",
                    },
                )
                if booking.status != "completed":
                    booking.status = "completed"
                    booking.save(update_fields=["status", "updated_at"])
                m.DiagnosticReview.objects.get_or_create(
                    booking=booking,
                    defaults={
                        "rating": 4 + (center_index + review_index) % 2,
                        "text": "Fictional demo review for this diagnostic center. No real service experience.",
                        "status": "published",
                    },
                )

        # Publish one doctor education post each plus a few patient community posts.
        doctor_posts = []
        for index, (user, _profile, _chamber) in enumerate(doctors):
            post, _ = m.Post.objects.get_or_create(
                author=user,
                text=f"Demo health education: {SPECIALTIES[index]} topic {index + 1}. Fictional content, not individual medical advice.",
                defaults={"status": "published"},
            )
            if post.status == "pending":
                post.status = "published"
                post.save(update_fields=["status", "updated_at"])
            doctor_posts.append(post)
        for index in range(3):
            m.Post.objects.get_or_create(
                author=patients[index],
                text=f"Fictional community introduction {index + 1}. No real patient information.",
                defaults={"status": "published"},
            )
        for post_index, post in enumerate(doctor_posts):
            for reply_index in range(2):
                author = patients[(post_index * 2 + reply_index) % len(patients)]
                m.Comment.objects.get_or_create(
                    post=post,
                    author=author,
                    defaults={
                        "text": "Thank you for sharing this fictional educational post.",
                        "published": True,
                    },
                )
            m.Reaction.objects.get_or_create(post=post, user=patients[post_index])

        # Every seeded review is backed by a completed appointment and unique reservation slot.
        dhaka_today = timezone.now().astimezone(DHAKA).date()
        past_day = dhaka_today - timedelta(days=30)
        for doctor_index, (_user, profile, chamber) in enumerate(doctors):
            for review_index in range(2):
                patient = patients[(doctor_index * 2 + review_index) % len(patients)]
                starts_at = datetime.combine(
                    past_day - timedelta(days=doctor_index * 2 + review_index), time(10 + review_index), DHAKA
                )
                appointment, _ = m.Appointment.objects.get_or_create(
                    patient=patient,
                    provider=profile,
                    chamber=chamber,
                    starts_at=starts_at,
                    defaults={
                        "ends_at": starts_at + timedelta(minutes=chamber.duration_minutes),
                        "status": "completed",
                        "fee": chamber.fee,
                        "expires_at": starts_at,
                    },
                )
                if appointment.status != "completed":
                    appointment.status = "completed"
                    appointment.save(update_fields=["status", "updated_at"])
                m.Review.objects.get_or_create(
                    appointment=appointment,
                    defaults={
                        "rating": 4 + (doctor_index + review_index) % 2,
                        "text": "Fictional demo review for the interface. No real visit or patient experience.",
                        "status": "published",
                    },
                )

        # Preserve one complete sample patient workflow (appointment, record, queue, diagnostic booking, message).
        patient = patients[0]
        doctor_user, doctor_profile, chamber = doctors[0]
        # Leave the original one-doctor sample slot (10:00) intact when upgrading old demo data.
        tomorrow = datetime.combine(dhaka_today + timedelta(days=1), time(16), DHAKA)
        upcoming, _ = m.Appointment.objects.get_or_create(
            patient=patient,
            provider=doctor_profile,
            chamber=chamber,
            starts_at=tomorrow,
            defaults={
                "ends_at": tomorrow + timedelta(minutes=chamber.duration_minutes),
                "status": "confirmed",
                "fee": chamber.fee,
                "expires_at": tomorrow,
            },
        )
        if upcoming.status in ["requested", "confirmed"]:
            m.Reservation.objects.get_or_create(
                appointment=upcoming,
                defaults={
                    "provider": doctor_profile,
                    "starts_at": upcoming.starts_at,
                    "ends_at": upcoming.ends_at,
                },
            )
        sample_completed = (
            m.Appointment.objects.filter(patient=patient, provider=doctor_profile, status="completed")
            .order_by("starts_at")
            .first()
        )
        if sample_completed:
            m.MedicalRecord.objects.get_or_create(
                appointment=sample_completed,
                defaults={
                    "summary": "Fictional demonstration consultation; not medical advice.",
                    "findings": "No real patient information.",
                },
            )
        queue, _ = m.ServiceQueue.objects.get_or_create(
            key=f"{doctor_profile.pk}:{chamber.pk}:{dhaka_today}:",
            defaults={"provider": doctor_profile, "chamber": chamber, "date": dhaka_today, "next_serial": 2},
        )
        m.QueueEntry.objects.get_or_create(
            queue=queue,
            serial=1,
            defaults={"patient": patient, "status": "waiting"},
        )
        first, second = sorted([patient.pk, doctor_user.pk])
        conversation, _ = m.Conversation.objects.get_or_create(first_id=first, second_id=second)
        m.Message.objects.get_or_create(
            conversation=conversation,
            sender=patient,
            text="Fictional demo message showing healthcare coordination.",
        )
        test = m.DiagnosticTest.objects.filter(provider=centers[0][1], available=True).first()
        if test:
            m.DiagnosticBooking.objects.get_or_create(
                patient=patient,
                test=test,
                preferred_at=tomorrow,
                defaults={
                    "price": test.price,
                    "turnaround_hours": test.turnaround_hours,
                    "requires_sample": test.requires_sample,
                    "status": "confirmed",
                },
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
                starts_at=timezone.now() - timedelta(days=1),
                ends_at=timezone.now() + timedelta(days=365),
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Fictional demo ready: 20 patients, 10 doctors, 10 diagnostic centers, 40 test listings, doctor and center posts/reviews, plus sample appointments, queue, messages, and bookings."
            )
        )
        self.stdout.write("Demo password for newly created accounts: DemoOnly!Change2026")
        self.stdout.write(
            "Accounts: patient@demo.example, doctor@demo.example, center@demo.example; additional users are patient02..20, doctor02..10, center02..10 @demo.example."
        )
