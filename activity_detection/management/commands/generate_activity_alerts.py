from django.core.management.base import BaseCommand

from organizations.models import Organization

from activity_detection.services import (
    generate_activity_alerts,
    generate_alerts_for_all_organizations,
)


class Command(BaseCommand):
    help = 'Generate explainable activity decline alerts.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--organization',
            dest='organization_slug',
            help='Organization slug to generate alerts only for one tenant.',
        )

    def handle(self, *args, **options):
        organization_slug = options.get('organization_slug')

        if organization_slug:
            organization = Organization.objects.get(slug=organization_slug)
            alerts = generate_activity_alerts(organization)
        else:
            alerts = generate_alerts_for_all_organizations()

        self.stdout.write(
            self.style.SUCCESS(
                f'Generated or updated {len(alerts)} activity alert(s).'
            )
        )
