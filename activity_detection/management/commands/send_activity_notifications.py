from django.core.management.base import BaseCommand

from activity_detection.services import send_activity_notifications
from organizations.models import Organization


class Command(BaseCommand):
    help = 'Send activity alert notifications synchronously without Celery.'

    def add_arguments(self, parser):
        parser.add_argument('--organization', dest='organization_slug')

    def handle(self, *args, **options):
        organization = None

        if options['organization_slug']:
            organization = Organization.objects.get(
                slug=options['organization_slug'],
                is_active=True,
            )

        sent = send_activity_notifications(organization=organization)
        self.stdout.write(
            self.style.SUCCESS(f'Sent {sent} activity notification email(s).')
        )
