from .features import build_feature_record
from .model_registry import load_model
from .rules import combine_rule_and_ml


class ActivityRiskPredictor:
    def __init__(self, model_bundle=None, model_version=None, model_dir=None):
        self.model_bundle = model_bundle
        self.model_version = model_version
        self.model_dir = model_dir

    def get_model_bundle(self):
        if self.model_bundle is None:
            self.model_bundle = load_model(
                version=self.model_version,
                model_dir=self.model_dir,
            )

        return self.model_bundle

    def predict_for_athlete(self, athlete, period):
        record = build_feature_record(athlete, period=period)
        bundle = self.get_model_bundle()
        ml_result = {
            'is_anomaly': False,
            'model_version': None,
            'model_type': None,
            'model_available': False,
        }

        if bundle is not None:
            metadata = bundle['metadata']
            model_organization = metadata.get('organization_slug')

            if (
                model_organization
                and model_organization != athlete.organization.slug
            ):
                ml_result['reason'] = 'model_organization_mismatch'
            else:
                prediction = bundle['model'].predict([record['features']])[0]
                ml_result = {
                    'is_anomaly': prediction == -1,
                    'model_version': metadata['version'],
                    'model_type': metadata['type'],
                    'model_available': True,
                }

        combined = combine_rule_and_ml(
            athlete,
            record['metrics'],
            ml_result,
        )

        return {
            **combined,
            'metrics': record['metrics'],
            'ml': ml_result,
        }
