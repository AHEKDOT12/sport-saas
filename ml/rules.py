from activity_detection.models import ActivityAlert
from activity_detection.services import (
    evaluate_activity_rules,
    get_or_create_detection_settings,
    has_insufficient_data,
)


def is_risky_level(risk_level):
    return risk_level in {
        ActivityAlert.RISK_LOW,
        ActivityAlert.RISK_MEDIUM,
        ActivityAlert.RISK_HIGH,
    }


def risk_to_bool(result):
    if result is None:
        return False

    return is_risky_level(result['risk_level'])


def evaluate_rules_for_metrics(athlete, metrics):
    return evaluate_activity_rules(
        athlete,
        metrics,
        get_or_create_detection_settings(athlete.organization),
    )


def combine_rule_and_ml(athlete, metrics, ml_result):
    settings = get_or_create_detection_settings(athlete.organization)

    if has_insufficient_data(metrics, settings):
        return {
            'risk_level': ActivityAlert.RISK_INSUFFICIENT_DATA,
            'strategy': 'combined',
            'title': 'Insufficient data',
            'explanation': (
                'Not enough marked activity to combine rules and ML safely.'
            ),
            'rule_triggered': False,
            'ml_triggered': False,
            'triggered_rules': ['insufficient_data'],
        }

    rule_result = evaluate_activity_rules(athlete, metrics, settings)
    rule_triggered = risk_to_bool(rule_result)
    ml_triggered = bool(ml_result and ml_result.get('is_anomaly'))
    excused_count = metrics.get('excused_or_exempt_current_30d') or 0

    if rule_triggered and ml_triggered:
        risk_level = rule_result['risk_level']

        if risk_level == ActivityAlert.RISK_LOW:
            risk_level = ActivityAlert.RISK_MEDIUM

        return {
            'risk_level': risk_level,
            'strategy': 'combined',
            'title': 'Rules and anomaly detector agree',
            'explanation': (
                f'{rule_result["explanation"]} ML detected an unusual '
                'activity pattern. No confidence percentage is reported.'
            ),
            'rule_triggered': True,
            'ml_triggered': True,
            'triggered_rules': rule_result['triggered_rules'],
        }

    if rule_triggered:
        return {
            'risk_level': rule_result['risk_level'],
            'strategy': 'rules',
            'title': rule_result['title'],
            'explanation': rule_result['explanation'],
            'rule_triggered': True,
            'ml_triggered': False,
            'triggered_rules': rule_result['triggered_rules'],
        }

    if ml_triggered and excused_count:
        return {
            'risk_level': 'stable',
            'strategy': 'ml_suppressed',
            'title': 'ML signal suppressed by excused absences',
            'explanation': (
                'The anomaly detector found an unusual pattern, but excused '
                'or exempt absences reduce the risk signal.'
            ),
            'rule_triggered': False,
            'ml_triggered': True,
            'triggered_rules': [],
        }

    if ml_triggered:
        return {
            'risk_level': ActivityAlert.RISK_LOW,
            'strategy': 'ml',
            'title': 'Anomalous activity pattern',
            'explanation': (
                'The anomaly detector found an unusual activity pattern. '
                'No confidence percentage is reported.'
            ),
            'rule_triggered': False,
            'ml_triggered': True,
            'triggered_rules': [],
        }

    return {
        'risk_level': 'stable',
        'strategy': 'stable',
        'title': 'No activity decline detected',
        'explanation': 'Rules and anomaly detector did not find a decline.',
        'rule_triggered': False,
        'ml_triggered': False,
        'triggered_rules': [],
    }
