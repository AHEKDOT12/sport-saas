import csv
import hashlib
import hmac
import json
from datetime import datetime, time, timedelta

from django.conf import settings
from django.utils import timezone

from dojo.models import Student
from organizations.models import Organization

from .models import ActivityAlert
from .services import (
    Period,
    calculate_attendance_change,
    calculate_attendance_rate,
    calculate_consecutive_absences,
    calculate_points,
    count_achievements_by_importance,
    days_since,
    evaluate_activity_rules,
    get_activity_dates,
    get_age_group,
    get_last_achievement_at,
    get_or_create_detection_settings,
    percent_change,
)


DATASET_FIELDS = [
    'athlete_hash',
    'sport_code',
    'age_group',
    'period_start',
    'period_end',
    'attendance_rate_current',
    'attendance_rate_previous',
    'attendance_change',
    'consecutive_absences',
    'points_current',
    'points_previous',
    'points_change',
    'points_per_session',
    'small_achievements',
    'major_achievements',
    'days_since_last_achievement',
    'days_since_last_activity',
    'risk_label',
    'coach_confirmed_decline',
]


def parse_date(value):
    return datetime.strptime(value, '%Y-%m-%d').date()


def build_periods(date_from, date_to):
    start = timezone.make_aware(datetime.combine(date_from, time.min))
    end = timezone.make_aware(datetime.combine(date_to + timedelta(days=1), time.min))
    length = end - start

    return (
        Period(start=start, end=end),
        Period(start=start - length, end=start),
    )


def get_athlete_hash(athlete):
    message = f'{athlete.organization_id}:{athlete.id}'.encode()
    key = settings.SECRET_KEY.encode()

    return hmac.new(key, message, hashlib.sha256).hexdigest()


def get_latest_coach_confirmation(athlete):
    alert = (
        ActivityAlert.objects
        .filter(organization=athlete.organization, athlete=athlete)
        .order_by('-created_at')
        .first()
    )

    if alert is None:
        return False

    reason = f'{alert.resolution_reason} {alert.coach_feedback}'.lower()

    return 'confirm' in reason or 'подтверж' in reason


def get_last_activity_at_before(athlete, period_end):
    dates = [value for value in get_activity_dates(athlete) if value < period_end]

    return dates[-1] if dates else None


def build_rule_metrics(athlete, current_period, previous_period):
    current_attendance = calculate_attendance_rate(athlete, current_period)
    previous_attendance = calculate_attendance_rate(athlete, previous_period)
    current_points = calculate_points(athlete, current_period)
    previous_points = calculate_points(athlete, previous_period)
    achievements = count_achievements_by_importance(athlete, current_period)
    last_achievement_at = get_last_achievement_at(athlete)
    last_activity_at = get_last_activity_at_before(athlete, current_period.end)
    attended_trainings = current_attendance['attended']

    return {
        'attendance_current_30d': current_attendance['rate'],
        'attendance_previous_30d': previous_attendance['rate'],
        'attendance_change': calculate_attendance_change(
            current_attendance['rate'],
            previous_attendance['rate'],
        ),
        'attendance_current_marked': current_attendance['marked'],
        'attendance_previous_marked': previous_attendance['marked'],
        'excused_or_exempt_current_30d': (
            current_attendance['excused_or_exempt']
        ),
        'consecutive_absences': calculate_consecutive_absences(athlete),
        'attended_trainings': attended_trainings,
        'points_current_30d': current_points,
        'points_previous_30d': previous_points,
        'points_change': percent_change(current_points, previous_points),
        'points_per_training': (
            round(current_points / attended_trainings, 2)
            if attended_trainings
            else None
        ),
        'small_achievements': achievements['small'],
        'significant_achievements': achievements['medium'],
        'major_achievements': achievements['major'],
        'days_since_last_achievement': days_since(
            last_achievement_at,
            current_period.end,
        ),
        'days_since_last_activity': days_since(
            last_activity_at,
            current_period.end,
        ),
        'tenure_days': max(0, (current_period.end - athlete.joined_at).days),
        'age_group': get_age_group(athlete.age),
        'sport': athlete.group.organization_sport.sport.code,
        'group': athlete.group.name,
        'sport_level': athlete.sport_level,
    }


def build_dataset_row(athlete, current_period, previous_period):
    metrics = build_rule_metrics(athlete, current_period, previous_period)
    evaluation = evaluate_activity_rules(
        athlete,
        metrics,
        get_or_create_detection_settings(athlete.organization),
    )
    risk_label = 'stable'

    if evaluation is not None:
        risk_label = evaluation['risk_level']

    return {
        'athlete_hash': get_athlete_hash(athlete),
        'sport_code': athlete.group.organization_sport.sport.code,
        'age_group': metrics['age_group'],
        'period_start': current_period.start.date().isoformat(),
        'period_end': (current_period.end.date() - timedelta(days=1)).isoformat(),
        'attendance_rate_current': metrics['attendance_current_30d'],
        'attendance_rate_previous': metrics['attendance_previous_30d'],
        'attendance_change': metrics['attendance_change'],
        'consecutive_absences': metrics['consecutive_absences'],
        'points_current': metrics['points_current_30d'],
        'points_previous': metrics['points_previous_30d'],
        'points_change': metrics['points_change'],
        'points_per_session': metrics['points_per_training'],
        'small_achievements': metrics['small_achievements'],
        'major_achievements': metrics['major_achievements'],
        'days_since_last_achievement': metrics['days_since_last_achievement'],
        'days_since_last_activity': metrics['days_since_last_activity'],
        'risk_label': risk_label,
        'coach_confirmed_decline': get_latest_coach_confirmation(athlete),
    }


def get_dataset_athletes(organization, sport_code=None):
    queryset = (
        organization.students
        .filter(status=Student.STATUS_ACTIVE)
        .select_related(
            'group',
            'group__organization_sport',
            'group__organization_sport__sport',
        )
    )

    if sport_code:
        queryset = queryset.filter(group__organization_sport__sport__code=sport_code)

    return queryset


def export_activity_dataset(
    organization_slug,
    date_from,
    date_to,
    sport_code,
    output_format,
    output_path,
):
    organization = Organization.objects.get(slug=organization_slug)
    current_period, previous_period = build_periods(
        parse_date(date_from),
        parse_date(date_to),
    )
    rows = [
        build_dataset_row(athlete, current_period, previous_period)
        for athlete in get_dataset_athletes(organization, sport_code)
    ]

    if output_format == 'json':
        with open(output_path, 'w', encoding='utf-8') as file:
            json.dump(rows, file, ensure_ascii=False, indent=2)
    else:
        with open(output_path, 'w', encoding='utf-8', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=DATASET_FIELDS)
            writer.writeheader()
            writer.writerows(rows)

    return rows
