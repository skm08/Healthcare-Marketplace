from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import close_old_connections
from rest_framework.exceptions import ValidationError

from apps.marketplace import models as m
from apps.marketplace import services

pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.mysql, pytest.mark.concurrency]


def test_concurrent_patients_cannot_reserve_same_provider_slot(actors, chamber, future):
    gate = Barrier(2)

    def book(patient):
        close_old_connections()
        gate.wait(timeout=10)
        try:
            return services.book_appointment(patient, chamber.pk, future).pk
        except ValidationError:
            return None
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(book, [actors["patient"], actors["other"]]))

    assert sum(result is not None for result in results) == 1
    assert m.Appointment.objects.filter(provider=chamber.provider, starts_at=future).count() == 1
    assert m.Reservation.objects.filter(provider=chamber.provider, starts_at=future).count() == 1
