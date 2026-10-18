from datetime import datetime, time, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from apps.marketplace import models as m
from apps.marketplace.services import DHAKA


@pytest.fixture
def actors(db):
    users = {}
    for key, role in [
        ("patient", "patient"),
        ("other", "patient"),
        ("doctor", "doctor"),
        ("doctor2", "doctor"),
        ("center", "center"),
        ("center2", "center"),
    ]:
        users[key] = get_user_model().objects.create_user(
            email=f"{key}@example.test", password="Strong!Pass2026", role=role, full_name=key
        )
        if role != "patient":
            m.ProviderProfile.objects.create(user=users[key], verification="approved", district="Dhaka")
    return users


@pytest.fixture
def chamber(actors):
    chamber = m.Chamber.objects.create(
        provider=actors["doctor"].provider_profile,
        name="Test Chamber",
        address="Dhaka",
        district="Dhaka",
        fee="500",
        duration_minutes=15,
    )
    for weekday in range(7):
        m.Schedule.objects.create(chamber=chamber, weekday=weekday, start_time=time(8), end_time=time(20))
    return chamber


@pytest.fixture
def future():
    return datetime.combine(timezone.now().astimezone(DHAKA).date() + timedelta(days=1), time(10), DHAKA)


@pytest.fixture
def diagnostic(actors):
    return m.DiagnosticTest.objects.create(
        provider=actors["center"].provider_profile,
        name="CBC",
        category="Blood",
        price="450",
        turnaround_hours=24,
        requires_sample=True,
    )


@pytest.fixture
def client():
    return APIClient()
