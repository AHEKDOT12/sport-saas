import json

from django.core.management.base import BaseCommand, CommandError

from organizations.models import Organization

from ml.dataset import build_activity_dataset
from ml.evaluation import compare_detection_strategies
from ml.model_registry import load_model


class Command(BaseCommand):
    help = 'Evaluate rules, ML and combined Activity Decline Detection.'

    def add_arguments(self, parser):
        parser.add_argument('--organization')
        parser.add_argument('--sport')
        parser.add_argument('--model-version')
        parser.add_argument('--model-dir')

    def handle(self, *args, **options):
        try:
            bundle = load_model(
                version=options['model_version'],
                model_dir=options['model_dir'],
            )

            if bundle is None:
                raise CommandError('No trained activity model found.')

            organization = None

            if options['organization']:
                organization = Organization.objects.get(
                    slug=options['organization'],
                )
                model_organization = bundle['metadata'].get(
                    'organization_slug',
                )

                if (
                    model_organization
                    and model_organization != organization.slug
                ):
                    raise CommandError(
                        'Model was trained for a different organization.'
                    )

            rows = build_activity_dataset(
                organization=organization,
                sport_code=options['sport'],
            )
            metrics = compare_detection_strategies(rows, bundle['model'])
        except CommandError:
            raise
        except Exception as exc:
            raise CommandError(str(exc)) from exc

        payload = {
            'model': {
                'version': bundle['metadata']['version'],
                'type': bundle['metadata']['type'],
                'dataset_size': len(rows),
            },
            'evaluation': metrics,
        }
        self.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2))
