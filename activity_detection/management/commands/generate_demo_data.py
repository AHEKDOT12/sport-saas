from django.core.management.base import BaseCommand

from activity_detection.demo_data import generate_demo_data


class Command(BaseCommand):
    help = 'Generate isolated demo organizations with marked demo activity data.'

    def handle(self, *args, **options):
        summaries = generate_demo_data()

        for summary in summaries:
            organization = summary['organization']
            self.stdout.write(
                self.style.SUCCESS(
                    f'{organization.slug}: '
                    f'{summary["sports"]} sports, '
                    f'{summary["branches"]} branches, '
                    f'{summary["coaches"]} coaches, '
                    f'{summary["groups"]} groups, '
                    f'{summary["athletes"]} athletes, '
                    f'{summary["alerts"]} alerts.'
                )
            )
