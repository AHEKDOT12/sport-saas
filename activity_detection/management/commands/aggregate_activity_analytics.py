import json

from django.core.management.base import BaseCommand

from activity_detection.services import build_aggregated_activity_analytics
from organizations.models import Organization


class Command(BaseCommand):
    help = 'Build aggregated activity analytics synchronously without Celery.'

    def add_arguments(self, parser):
        parser.add_argument('--organization', dest='organization_slug')

    def handle(self, *args, **options):
        organization = None

        if options['organization_slug']:
            organization = Organization.objects.get(
                slug=options['organization_slug'],
                is_active=True,
            )

        analytics = build_aggregated_activity_analytics(
            organization=organization,
        )
        self.stdout.write(json.dumps(analytics, ensure_ascii=False, indent=2))
