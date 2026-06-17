from activity_detection.dataset import get_latest_coach_confirmation
from activity_detection.services import (
    evaluate_activity_rules,
    get_active_athletes_queryset,
    get_or_create_detection_settings,
)

from .features import build_feature_record


def get_reference_label(athlete, metrics):
    if get_latest_coach_confirmation(athlete):
        return True, 'coach_confirmed_decline'

    evaluation = evaluate_activity_rules(
        athlete,
        metrics,
        get_or_create_detection_settings(athlete.organization),
    )

    if evaluation is None:
        return False, 'rules_fallback'

    if evaluation['risk_level'] == 'insufficient_data':
        return False, 'insufficient_data'

    return True, 'rules_fallback'


def build_activity_dataset(organization=None, sport_code=None, period=None, now=None):
    queryset = get_active_athletes_queryset(organization)

    if sport_code:
        queryset = queryset.filter(group__organization_sport__sport__code=sport_code)

    rows = []

    for athlete in queryset:
        record = build_feature_record(athlete, period=period, now=now)
        label, label_source = get_reference_label(athlete, record['metrics'])
        rows.append(
            {
                **record,
                'label': label,
                'label_source': label_source,
                'sport_code': athlete.group.organization_sport.sport.code,
                'organization_slug': athlete.organization.slug,
            }
        )

    return rows


def get_feature_matrix(rows):
    return [row['features'] for row in rows]


def get_labels(rows):
    return [row['label'] for row in rows]
