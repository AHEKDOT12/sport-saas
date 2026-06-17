from .rules import (
    combine_rule_and_ml,
    evaluate_rules_for_metrics,
    is_risky_level,
    risk_to_bool,
)


def bool_predictions_to_metrics(expected, predicted):
    true_positive = sum(
        1
        for expected_value, predicted_value in zip(expected, predicted)
        if expected_value and predicted_value
    )
    true_negative = sum(
        1
        for expected_value, predicted_value in zip(expected, predicted)
        if not expected_value and not predicted_value
    )
    false_positive = sum(
        1
        for expected_value, predicted_value in zip(expected, predicted)
        if not expected_value and predicted_value
    )
    false_negative = sum(
        1
        for expected_value, predicted_value in zip(expected, predicted)
        if expected_value and not predicted_value
    )

    precision = (
        true_positive / (true_positive + false_positive)
        if true_positive + false_positive
        else 0
    )
    recall = (
        true_positive / (true_positive + false_negative)
        if true_positive + false_negative
        else 0
    )
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0
    )

    return {
        'precision': round(precision, 4),
        'recall': round(recall, 4),
        'f1': round(f1, 4),
        'confusion_matrix': {
            'true_positive': true_positive,
            'true_negative': true_negative,
            'false_positive': false_positive,
            'false_negative': false_negative,
        },
        'false_warnings': false_positive,
        'missed_cases': false_negative,
    }


def evaluate_predictions(rows, predictions):
    expected = [row['label'] for row in rows]

    return bool_predictions_to_metrics(expected, predictions)


def compare_detection_strategies(rows, model):
    rule_predictions = []
    ml_predictions = []
    combined_predictions = []

    for row in rows:
        athlete = row['athlete']
        metrics = row['metrics']
        features = row['features']
        rule_result = evaluate_rules_for_metrics(athlete, metrics)
        ml_prediction = model.predict([features])[0] == -1
        combined = combine_rule_and_ml(
            athlete,
            metrics,
            {'is_anomaly': ml_prediction},
        )

        rule_predictions.append(risk_to_bool(rule_result))
        ml_predictions.append(ml_prediction)
        combined_predictions.append(is_risky_level(combined['risk_level']))

    return {
        'rules': evaluate_predictions(rows, rule_predictions),
        'ml': evaluate_predictions(rows, ml_predictions),
        'combined': evaluate_predictions(rows, combined_predictions),
        'label_sources': sorted({row['label_source'] for row in rows}),
    }
