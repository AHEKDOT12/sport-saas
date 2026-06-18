from django.core.management.base import BaseCommand

from activity_detection.services import calculate_daily_activity_features
from organizations.models import Organization


class Command(BaseCommand):
    help = 'Calculate activity features synchronously without Celery.'

    def add_arguments(self, parser):
        parser.add_argument('--organization', dest='organization_slug')

    def handle(self, *args, **options):
        organization = None

        if options['organization_slug']:
            organization = Organization.objects.get(
                slug=options['organization_slug'],
                is_active=True,
            )

        features = calculate_daily_activity_features(organization=organization)
        self.stdout.write(
            self.style.SUCCESS(f'Calculated features for {len(features)} athlete(s).')
        )
