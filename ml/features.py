from datetime import timedelta

from activity_detection.dataset import build_rule_metrics
from activity_detection.services import Period, get_periods


FEATURE_NAMES = [
    'attendance_rate_current',
    'attendance_rate_previous',
    'attendance_change',
    'attendance_current_marked',
    'attendance_previous_marked',
    'excused_or_exempt_current',
    'consecutive_absences',
    'points_current',
    'points_previous',
    'points_change',
    'points_per_session',
    'small_achievements',
    'significant_achievements',
    'major_achievements',
    'days_since_last_achievement',
    'days_since_last_activity',
    'tenure_days',
    'age_group_code',
]

AGE_GROUP_CODES = {
    'unknown': 0,
    'under_10': 1,
    '10_12': 2,
    '13_15': 3,
    '16_17': 4,
    '18_plus': 5,
}


def get_previous_period(period):
    length = period.end - period.start

    return Period(start=period.start - length, end=period.start)


def get_current_period(period=None, now=None):
    if period is not None:
        return period

    current, previous = get_periods(now)

    return current


def build_metrics_for_period(athlete, period=None, now=None):
    current_period = get_current_period(period, now)
    previous_period = get_previous_period(current_period)

    return build_rule_metrics(athlete, current_period, previous_period)


def normalize_value(value, default=0.0):
    if value is None:
        return default

    return float(value)


def vectorize_metrics(metrics):
    return [
        normalize_value(metrics['attendance_current_30d'], -1),
        normalize_value(metrics['attendance_previous_30d'], -1),
        normalize_value(metrics['attendance_change'], 0),
        normalize_value(metrics['attendance_current_marked'], 0),
        normalize_value(metrics['attendance_previous_marked'], 0),
        normalize_value(metrics['excused_or_exempt_current_30d'], 0),
        normalize_value(metrics['consecutive_absences'], 0),
        normalize_value(metrics['points_current_30d'], 0),
        normalize_value(metrics['points_previous_30d'], 0),
        normalize_value(metrics['points_change'], 0),
        normalize_value(metrics['points_per_training'], 0),
        normalize_value(metrics['small_achievements'], 0),
        normalize_value(metrics['significant_achievements'], 0),
        normalize_value(metrics['major_achievements'], 0),
        normalize_value(metrics['days_since_last_achievement'], 999),
        normalize_value(metrics['days_since_last_activity'], 999),
        normalize_value(metrics['tenure_days'], 0),
        normalize_value(AGE_GROUP_CODES.get(metrics['age_group'], 0), 0),
    ]


def build_feature_record(athlete, period=None, now=None):
    metrics = build_metrics_for_period(athlete, period=period, now=now)

    return {
        'athlete': athlete,
        'organization': athlete.organization,
        'metrics': metrics,
        'features': vectorize_metrics(metrics),
        'feature_names': FEATURE_NAMES,
    }
