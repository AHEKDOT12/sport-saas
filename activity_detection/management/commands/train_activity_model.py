from django.core.management.base import BaseCommand, CommandError

from ml.train import DEFAULT_CONTAMINATION, train_activity_model


class Command(BaseCommand):
    help = 'Train Activity Decline Detection anomaly model.'

    def add_arguments(self, parser):
        parser.add_argument('--organization')
        parser.add_argument('--sport')
        parser.add_argument('--model-version')
        parser.add_argument('--model-dir')
        parser.add_argument(
            '--contamination',
            type=float,
            default=DEFAULT_CONTAMINATION,
        )

    def handle(self, *args, **options):
        try:
            result = train_activity_model(
                organization_slug=options['organization'],
                sport_code=options['sport'],
                contamination=options['contamination'],
                version=options['model_version'],
                model_dir=options['model_dir'],
            )
        except Exception as exc:
            raise CommandError(str(exc)) from exc

        metadata = result['metadata']
        self.stdout.write(
            self.style.SUCCESS(
                f'Trained {metadata["type"]} model '
                f'{metadata["version"]} on {metadata["dataset_size"]} rows.'
            )
        )
        self.stdout.write(f'Model path: {result["path"]}')
