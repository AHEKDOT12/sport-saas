from dataclasses import dataclass
from datetime import datetime, timedelta

from django.core.mail import send_mail
from django.db.models import Count, Q, Sum
from django.utils import timezone

from dojo.models import (
    Attendance,
    PointEvent,
    PointRule,
    Student,
    StudentAchievement,
    TrainingSession,
)
from organizations.models import Organization

from .models import ActivityAlert, ActivityDetectionSettings


MODEL_VERSION = 'rules-v1'


@dataclass(frozen=True)
class Period:
    start: datetime
    end: datetime


def get_or_create_detection_settings(organization):
    settings, created = ActivityDetectionSettings.objects.get_or_create(
        organization=organization,
    )

    return settings


def percent_change(current, previous):
    if previous in (None, 0):
        if current in (None, 0):
            return 0

        return 100

    return round((current - previous) / previous * 100, 2)


def safe_percent(numerator, denominator):
    if not denominator:
        return None

    return round(numerator / denominator * 100, 2)


def get_periods(now=None):
    now = now or timezone.now()
    current = Period(start=now - timedelta(days=30), end=now)
    previous = Period(
        start=now - timedelta(days=60),
        end=now - timedelta(days=30),
    )

    return current, previous


def get_relevant_attendances(athlete, period=None):
    queryset = Attendance.objects.filter(
        athlete=athlete,
        session__organization=athlete.organization,
        session__status=TrainingSession.STATUS_COMPLETED,
    ).select_related('session')

    if period is not None:
        queryset = queryset.filter(
            session__scheduled_at__gte=period.start,
            session__scheduled_at__lt=period.end,
        )

    return queryset


def calculate_attendance_rate(athlete, period):
    attendances = get_relevant_attendances(athlete, period)
    attended = attendances.filter(
        status__in=[
            Attendance.STATUS_PRESENT,
            Attendance.STATUS_LATE,
        ]
    ).count()
    absences = attendances.filter(status=Attendance.STATUS_ABSENT).count()
    excused = attendances.filter(
        status__in=[
            Attendance.STATUS_EXCUSED,
            Attendance.STATUS_EXEMPT,
        ]
    ).count()
    marked = attended + absences

    return {
        'rate': safe_percent(attended, marked),
        'attended': attended,
        'absences': absences,
        'excused_or_exempt': excused,
        'marked': marked,
    }


def calculate_consecutive_absences(athlete):
    attendances = list(
        get_relevant_attendances(athlete)
        .exclude(status=Attendance.STATUS_UNMARKED)
        .order_by('-session__scheduled_at')
    )
    consecutive = 0

    for attendance in attendances:
        if attendance.status == Attendance.STATUS_ABSENT:
            consecutive += 1
            continue

        break

    return consecutive


def calculate_points(athlete, period):
    return PointEvent.objects.filter(
        Q(athlete=athlete) | Q(student=athlete),
        organization=athlete.organization,
        created_at__gte=period.start,
        created_at__lt=period.end,
    ).distinct().aggregate(total=Sum('points'))['total'] or 0


def count_achievements_by_importance(athlete, period):
    base_queryset = StudentAchievement.objects.filter(
        student=athlete,
        organization=athlete.organization,
        awarded_at__gte=period.start,
        awarded_at__lt=period.end,
    )

    return {
        'small': base_queryset.filter(
            importance=PointRule.IMPORTANCE_SMALL,
        ).count(),
        'medium': base_queryset.filter(
            importance=PointRule.IMPORTANCE_MEDIUM,
        ).count(),
        'major': base_queryset.filter(
            importance=PointRule.IMPORTANCE_MAJOR,
        ).count(),
    }


def get_last_achievement_at(athlete):
    achievement = (
        StudentAchievement.objects
        .filter(student=athlete, organization=athlete.organization)
        .order_by('-awarded_at')
        .first()
    )

    return achievement.awarded_at if achievement else None


def get_activity_dates(athlete):
    attendance_dates = list(
        get_relevant_attendances(athlete)
        .filter(
            status__in=[
                Attendance.STATUS_PRESENT,
                Attendance.STATUS_LATE,
            ]
        )
        .values_list('session__scheduled_at', flat=True)
    )
    point_dates = list(
        PointEvent.objects.filter(
            Q(athlete=athlete) | Q(student=athlete),
            organization=athlete.organization,
        ).distinct().values_list('created_at', flat=True)
    )
    achievement_dates = list(
        StudentAchievement.objects.filter(
            student=athlete,
            organization=athlete.organization,
        ).values_list('awarded_at', flat=True)
    )

    return sorted(attendance_dates + point_dates + achievement_dates)


def calculate_average_interval_days(activity_dates):
    if len(activity_dates) < 2:
        return None

    intervals = []

    for previous, current in zip(activity_dates, activity_dates[1:]):
        intervals.append((current - previous).total_seconds() / 86400)

    return round(sum(intervals) / len(intervals), 2)


def days_since(value, now):
    if value is None:
        return None

    return max(0, (now - value).days)


def get_age_group(age):
    if age is None:
        return 'unknown'

    if age < 10:
        return 'under_10'

    if age < 13:
        return '10_12'

    if age < 16:
        return '13_15'

    if age < 18:
        return '16_17'

    return '18_plus'


def calculate_athlete_metrics(athlete, now=None):
    now = now or timezone.now()
    current_period, previous_period = get_periods(now)
    current_attendance = calculate_attendance_rate(athlete, current_period)
    previous_attendance = calculate_attendance_rate(athlete, previous_period)
    current_points = calculate_points(athlete, current_period)
    previous_points = calculate_points(athlete, previous_period)
    current_achievements = count_achievements_by_importance(
        athlete,
        current_period,
    )
    last_achievement_at = get_last_achievement_at(athlete)
    activity_dates = get_activity_dates(athlete)
    last_activity_at = activity_dates[-1] if activity_dates else None
    sport = athlete.group.organization_sport.sport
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
        'small_achievements': current_achievements['small'],
        'significant_achievements': current_achievements['medium'],
        'major_achievements': current_achievements['major'],
        'days_since_last_achievement': days_since(last_achievement_at, now),
        'days_since_last_activity': days_since(last_activity_at, now),
        'average_activity_interval_days': (
            calculate_average_interval_days(activity_dates)
        ),
        'tenure_days': max(0, (now - athlete.joined_at).days),
        'age_group': get_age_group(athlete.age),
        'sport': sport.code,
        'group': athlete.group.name,
        'sport_level': athlete.sport_level,
    }


def calculate_attendance_change(current, previous):
    if current is None or previous is None:
        return None

    return round(current - previous, 2)


def has_insufficient_data(metrics, settings):
    marked_sessions = (
        metrics['attendance_current_marked']
        + metrics['attendance_previous_marked']
    )

    return (
        metrics['tenure_days'] < settings.minimum_tenure_days
        or marked_sessions < settings.minimum_marked_sessions
    )


def evaluate_activity_rules(athlete, metrics, settings):
    if has_insufficient_data(metrics, settings):
        return {
            'risk_level': ActivityAlert.RISK_INSUFFICIENT_DATA,
            'title': 'Недостаточно данных',
            'explanation': (
                'Недостаточно данных: стаж '
                f'{metrics["tenure_days"]} дн., отмеченных занятий '
                f'{metrics["attendance_current_marked"] + metrics["attendance_previous_marked"]}.'
            ),
            'triggered_rules': ['insufficient_data'],
        }

    triggered = []
    explanations = []

    attendance_change = metrics['attendance_change']
    if (
        attendance_change is not None
        and attendance_change < -settings.attendance_decline_percent
    ):
        triggered.append('attendance_decline')
        explanations.append(
            'посещаемость снизилась '
            f'с {metrics["attendance_previous_30d"]}% '
            f'до {metrics["attendance_current_30d"]}%'
        )

    if metrics['consecutive_absences'] >= settings.consecutive_absences_threshold:
        triggered.append('consecutive_absences')
        explanations.append(
            f'{metrics["consecutive_absences"]} пропуска подряд'
        )

    if metrics['points_change'] < -settings.points_decline_percent:
        triggered.append('points_decline')
        explanations.append(
            'баллы снизились '
            f'с {metrics["points_previous_30d"]} '
            f'до {metrics["points_current_30d"]}'
        )

    if (
        metrics['days_since_last_activity'] is not None
        and metrics['days_since_last_activity'] > settings.inactivity_days_threshold
    ):
        triggered.append('inactivity')
        explanations.append(
            f'нет активности {metrics["days_since_last_activity"]} дней'
        )

    if (
        metrics['days_since_last_achievement'] is not None
        and metrics['days_since_last_achievement']
        > settings.achievement_inactivity_days_threshold
    ):
        triggered.append('achievement_inactivity')
        explanations.append(
            'нет достижений '
            f'{metrics["days_since_last_achievement"]} дней'
        )

    decline_indicators = {
        'attendance': 'attendance_decline' in triggered,
        'points': 'points_decline' in triggered,
        'activity': 'inactivity' in triggered,
        'achievements': 'achievement_inactivity' in triggered,
    }
    declined_count = sum(1 for value in decline_indicators.values() if value)

    if declined_count >= 2:
        triggered.append('multiple_declines')
        explanations.append(
            f'одновременно снизились {declined_count} показателя'
        )

    if not triggered:
        return None

    risk_level = ActivityAlert.RISK_LOW

    if 'multiple_declines' in triggered or len(triggered) >= 3:
        risk_level = ActivityAlert.RISK_HIGH
    elif len(triggered) >= 2:
        risk_level = ActivityAlert.RISK_MEDIUM

    if metrics['excused_or_exempt_current_30d']:
        explanations.append(
            'уважительные пропуски учтены отдельно: '
            f'{metrics["excused_or_exempt_current_30d"]}'
        )

    return {
        'risk_level': risk_level,
        'title': 'Риск снижения активности',
        'explanation': '; '.join(explanations) + '.',
        'triggered_rules': triggered,
    }


def create_or_update_alert(athlete, evaluation, metrics):
    existing_alert = ActivityAlert.objects.filter(
        organization=athlete.organization,
        athlete=athlete,
        status=ActivityAlert.STATUS_OPEN,
        model_version=MODEL_VERSION,
    ).order_by('-created_at').first()

    defaults = {
        'group': athlete.group,
        'sport': athlete.group.organization_sport.sport,
        'risk_level': evaluation['risk_level'],
        'title': evaluation['title'],
        'explanation': evaluation['explanation'],
        'metrics_snapshot': {
            **metrics,
            'triggered_rules': evaluation['triggered_rules'],
        },
        'model_version': MODEL_VERSION,
    }

    if existing_alert is not None:
        for field, value in defaults.items():
            setattr(existing_alert, field, value)
        existing_alert.save(update_fields=list(defaults.keys()))

        return existing_alert, False

    return ActivityAlert.objects.create(
        organization=athlete.organization,
        athlete=athlete,
        **defaults,
    ), True


def analyze_athlete(athlete, now=None):
    settings = get_or_create_detection_settings(athlete.organization)
    metrics = calculate_athlete_metrics(athlete, now=now)
    evaluation = evaluate_activity_rules(athlete, metrics, settings)

    if evaluation is None:
        return None, metrics

    alert, created = create_or_update_alert(athlete, evaluation, metrics)

    return alert, metrics


def get_active_athletes_queryset(organization=None):
    queryset = Student.objects.filter(status=Student.STATUS_ACTIVE).select_related(
        'organization',
        'group',
        'group__organization_sport',
        'group__organization_sport__sport',
    )

    if organization is not None:
        queryset = queryset.filter(organization=organization)

    return queryset


def generate_activity_alerts(organization=None, now=None):
    created_or_updated = []

    for athlete in get_active_athletes_queryset(organization):
        alert, metrics = analyze_athlete(athlete, now=now)

        if alert is not None:
            created_or_updated.append(alert)

    return created_or_updated


def generate_alerts_for_all_organizations(now=None):
    alerts = []

    for organization in Organization.objects.filter(is_active=True):
        alerts.extend(generate_activity_alerts(organization, now=now))

    return alerts


def calculate_daily_activity_features(organization=None, now=None):
    calculated = []

    for athlete in get_active_athletes_queryset(organization):
        metrics = calculate_athlete_metrics(athlete, now=now)
        calculated.append(
            {
                'athlete_id': athlete.id,
                'organization_id': athlete.organization_id,
                'metrics': metrics,
            }
        )

    return calculated


def close_stale_activity_alerts(organization=None, days=30, now=None):
    now = now or timezone.now()
    cutoff = now - timedelta(days=days)
    queryset = ActivityAlert.objects.filter(
        status=ActivityAlert.STATUS_OPEN,
        created_at__lt=cutoff,
    ).select_related('organization', 'athlete')

    if organization is not None:
        queryset = queryset.filter(organization=organization)

    closed = []

    for alert in queryset:
        alert.resolve(
            None,
            reason='Closed automatically because the alert is stale.',
        )
        closed.append(alert)

    return closed


def build_aggregated_activity_analytics(organization=None):
    organizations = Organization.objects.filter(is_active=True)

    if organization is not None:
        organizations = organizations.filter(id=organization.id)

    analytics = []

    for current_organization in organizations:
        athletes = Student.objects.filter(
            organization=current_organization,
            status=Student.STATUS_ACTIVE,
        )
        sessions = TrainingSession.objects.filter(
            organization=current_organization,
        )
        alerts = ActivityAlert.objects.filter(organization=current_organization)

        analytics.append(
            {
                'organization': current_organization.slug,
                'athletes': athletes.count(),
                'sessions': sessions.count(),
                'points_total': (
                    PointEvent.objects
                    .filter(organization=current_organization)
                    .aggregate(total=Sum('points'))['total']
                    or 0
                ),
                'attendance': {
                    row['status']: row['count']
                    for row in Attendance.objects
                    .filter(session__organization=current_organization)
                    .values('status')
                    .annotate(count=Count('id'))
                },
                'activity_alerts': {
                    row['risk_level']: row['count']
                    for row in alerts
                    .values('risk_level')
                    .annotate(count=Count('id'))
                },
            }
        )

    return analytics


def send_activity_notifications(organization=None):
    organizations = Organization.objects.filter(is_active=True).select_related(
        'owner',
    )

    if organization is not None:
        organizations = organizations.filter(id=organization.id)

    sent = 0

    for current_organization in organizations:
        owner_email = current_organization.owner.email

        if not owner_email:
            continue

        open_count = ActivityAlert.objects.filter(
            organization=current_organization,
            status=ActivityAlert.STATUS_OPEN,
        ).count()

        if open_count == 0:
            continue

        sent += send_mail(
            subject='SportSkill activity alerts summary',
            message=(
                f'{current_organization.name}: '
                f'{open_count} open activity alert(s).'
            ),
            from_email=None,
            recipient_list=[owner_email],
            fail_silently=False,
        )

    return sent
