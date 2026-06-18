from django.core.management.base import BaseCommand

from activity_detection.services import close_stale_activity_alerts
from organizations.models import Organization


class Command(BaseCommand):
    help = 'Close stale activity alerts synchronously without Celery.'

    def add_arguments(self, parser):
        parser.add_argument('--organization', dest='organization_slug')
        parser.add_argument('--days', type=int, default=30)

    def handle(self, *args, **options):
        organization = None

        if options['organization_slug']:
            organization = Organization.objects.get(
                slug=options['organization_slug'],
                is_active=True,
            )

        closed = close_stale_activity_alerts(
            organization=organization,
            days=options['days'],
        )
        self.stdout.write(
            self.style.SUCCESS(f'Closed {len(closed)} stale alert(s).')
        )
