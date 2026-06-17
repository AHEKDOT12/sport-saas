import importlib.util
import statistics
from math import sqrt

from django.utils import timezone

from organizations.models import Organization

from .dataset import build_activity_dataset, get_feature_matrix
from .evaluation import compare_detection_strategies
from .features import FEATURE_NAMES
from .model_registry import build_version, save_model


DEFAULT_CONTAMINATION = 0.2
MIN_ISOLATION_FOREST_ROWS = 20


class QuantileAnomalyModel:
    def __init__(self, contamination=DEFAULT_CONTAMINATION):
        self.contamination = contamination
        self.means = []
        self.stdevs = []
        self.threshold = 0

    def fit(self, matrix):
        if not matrix:
            self.means = []
            self.stdevs = []
            self.threshold = 0
            return self

        columns = list(zip(*matrix))
        self.means = [statistics.mean(column) for column in columns]
        self.stdevs = [
            statistics.pstdev(column) or 1
            for column in columns
        ]
        scores = [self.score_row(row) for row in matrix]
        self.threshold = calculate_threshold(scores, self.contamination)

        return self

    def score_row(self, row):
        if not self.means:
            return 0

        total = 0

        for value, mean, stdev in zip(row, self.means, self.stdevs):
            total += abs(value - mean) / stdev

        return total / sqrt(len(self.means))

    def predict(self, matrix):
        return [
            -1 if self.score_row(row) > self.threshold else 1
            for row in matrix
        ]


def calculate_threshold(scores, contamination):
    if not scores:
        return 0

    sorted_scores = sorted(scores)
    contamination = min(max(contamination, 0.01), 0.49)
    index = int((1 - contamination) * (len(sorted_scores) - 1))

    return sorted_scores[index]


def can_use_isolation_forest(row_count):
    return (
        row_count >= MIN_ISOLATION_FOREST_ROWS
        and importlib.util.find_spec('sklearn') is not None
    )


def build_model(matrix, contamination):
    if can_use_isolation_forest(len(matrix)):
        from sklearn.ensemble import IsolationForest

        model = IsolationForest(
            contamination=contamination,
            random_state=42,
        )
        model.fit(matrix)

        return model, 'isolation_forest', {
            'contamination': contamination,
            'random_state': 42,
        }

    model = QuantileAnomalyModel(contamination=contamination)
    model.fit(matrix)

    return model, 'quantile_fallback', {
        'contamination': contamination,
        'reason': (
            'Isolation Forest requires scikit-learn and enough rows; '
            'the current environment did not satisfy both conditions.'
        ),
    }


def train_activity_model(
    organization_slug=None,
    sport_code=None,
    contamination=DEFAULT_CONTAMINATION,
    version=None,
    model_dir=None,
):
    organization = None

    if organization_slug:
        organization = Organization.objects.get(slug=organization_slug)

    rows = build_activity_dataset(
        organization=organization,
        sport_code=sport_code,
    )
    matrix = get_feature_matrix(rows)
    model, model_type, parameters = build_model(matrix, contamination)
    metrics = compare_detection_strategies(rows, model) if rows else {}
    metadata = {
        'type': model_type,
        'version': version or build_version(),
        'trained_at': timezone.now().isoformat(),
        'features': FEATURE_NAMES,
        'parameters': parameters,
        'dataset_size': len(rows),
        'metrics': metrics,
        'organization_slug': organization_slug,
        'sport_code': sport_code,
    }
    path = save_model(model, metadata, model_dir=model_dir)

    return {
        'model': model,
        'metadata': metadata,
        'path': path,
    }
