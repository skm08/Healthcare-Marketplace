from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.marketplace.models import Appointment, ProviderProfile
from apps.marketplace.services import expire_provider, retry_deadlock


@retry_deadlock
@transaction.atomic
def expire_one(provider_id):
    provider = ProviderProfile.objects.select_for_update().get(pk=provider_id)
    expire_provider(provider, timezone.now())


class Command(BaseCommand):
    help = "Release expired pending reservations. Schedule at least once per minute."

    def handle(self, *args, **options):
        ids = (
            Appointment.objects.filter(status="requested", expires_at__lte=timezone.now())
            .values_list("provider_id", flat=True)
            .distinct()
        )
        count = 0
        for provider_id in list(ids):
            expire_one(provider_id)
            count += 1
        self.stdout.write(f"Processed {count} provider reservation sets.")
