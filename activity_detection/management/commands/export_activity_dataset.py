from django.core.management.base import BaseCommand, CommandError

from activity_detection.dataset import export_activity_dataset


class Command(BaseCommand):
    help = 'Export anonymized activity dataset for an organization.'

    def add_arguments(self, parser):
        parser.add_argument('--organization', required=True)
        parser.add_argument('--date-from', required=True)
        parser.add_argument('--date-to', required=True)
        parser.add_argument('--sport')
        parser.add_argument(
            '--format',
            default='csv',
            choices=['csv', 'json'],
        )
        parser.add_argument('--output', required=True)

    def handle(self, *args, **options):
        try:
            rows = export_activity_dataset(
                organization_slug=options['organization'],
                date_from=options['date_from'],
                date_to=options['date_to'],
                sport_code=options['sport'],
                output_format=options['format'],
                output_path=options['output'],
            )
        except Exception as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(
            self.style.SUCCESS(
                f'Exported {len(rows)} anonymized rows to {options["output"]}.'
            )
        )
