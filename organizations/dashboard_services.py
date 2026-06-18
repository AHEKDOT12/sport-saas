from datetime import timedelta

from django.db.models import Count, Q, Sum
from django.utils import timezone

from activity_detection.models import ActivityAlert
from dojo.models import (
    Attendance,
    Group,
    PointEvent,
    PointRule,
    Student,
    StudentAchievement,
    TrainingSession,
)
from dojo.services import (
    get_athlete_attendance_summary,
    get_group_attendance_summary,
    get_rank_info,
)
from organizations.models import OrganizationMember
from organizations.services import get_limit_usage, get_or_create_subscription


COACH_ROLES = (
    OrganizationMember.ROLE_OWNER,
    OrganizationMember.ROLE_ADMIN,
    OrganizationMember.ROLE_COACH,
    OrganizationMember.ROLE_ASSISTANT_COACH,
)

PERIOD_DAYS = {
    '30': 30,
    '60': 60,
    '90': 90,
}


def get_period_start(period_key):
    days = PERIOD_DAYS.get(period_key)

    if not days:
        return None

    return timezone.now() - timedelta(days=days)


def get_coach_queryset(organization):
    return (
        organization.members
        .filter(role__in=COACH_ROLES, is_active=True)
        .select_related('user')
        .order_by('user__first_name', 'user__username')
    )


def get_confirmed_alerts_queryset(organization):
    return organization.activity_alerts.filter(
        Q(resolution_reason__icontains='confirm')
        | Q(coach_feedback__icontains='confirm')
        | Q(resolution_reason__icontains='подтверж')
        | Q(coach_feedback__icontains='подтверж')
    )


def get_false_alerts_queryset(organization):
    return organization.activity_alerts.filter(
        Q(status=ActivityAlert.STATUS_DISMISSED)
        | Q(resolution_reason__icontains='false')
        | Q(coach_feedback__icontains='false')
        | Q(resolution_reason__icontains='ложн')
        | Q(coach_feedback__icontains='ложн')
    )


def build_bar_chart(rows, label_key='label', value_key='value'):
    max_value = max([row[value_key] for row in rows], default=0)
    chart = []

    for row in rows:
        value = row[value_key]
        chart.append(
            {
                **row,
                'percent': round(value / max_value * 100) if max_value else 0,
            }
        )

    return chart


def get_attendance_chart(organization, queryset=None):
    queryset = queryset or Attendance.objects.filter(
        session__organization=organization,
        athlete__organization=organization,
    )
    counts = {
        row['status']: row['total']
        for row in queryset.values('status').annotate(total=Count('id'))
    }
    rows = [
        {'label': 'Присутствовал', 'value': counts.get(Attendance.STATUS_PRESENT, 0)},
        {'label': 'Опоздал', 'value': counts.get(Attendance.STATUS_LATE, 0)},
        {'label': 'Отсутствовал', 'value': counts.get(Attendance.STATUS_ABSENT, 0)},
        {'label': 'Уважительно', 'value': counts.get(Attendance.STATUS_EXCUSED, 0)},
        {'label': 'Освобождён', 'value': counts.get(Attendance.STATUS_EXEMPT, 0)},
    ]

    return build_bar_chart(rows)


def get_points_chart(organization, queryset=None):
    queryset = queryset or PointEvent.objects.filter(organization=organization)
    rows = []

    for row in (
        queryset
        .values('category')
        .annotate(value=Sum('points'))
        .order_by('category')
    ):
        rows.append(
            {
                'label': row['category'] or PointRule.CATEGORY_OTHER,
                'value': row['value'] or 0,
            }
        )

    return build_bar_chart(rows)


def get_achievement_chart(organization, queryset=None):
    queryset = queryset or StudentAchievement.objects.filter(
        organization=organization,
    )
    counts = {
        row['importance']: row['total']
        for row in queryset.values('importance').annotate(total=Count('id'))
    }
    rows = [
        {'label': 'Небольшие', 'value': counts.get(PointRule.IMPORTANCE_SMALL, 0)},
        {'label': 'Значимые', 'value': counts.get(PointRule.IMPORTANCE_MEDIUM, 0)},
        {'label': 'Крупные', 'value': counts.get(PointRule.IMPORTANCE_MAJOR, 0)},
    ]

    return build_bar_chart(rows)


def get_alert_chart(organization, queryset=None):
    queryset = queryset or ActivityAlert.objects.filter(organization=organization)
    counts = {
        row['risk_level']: row['total']
        for row in queryset.values('risk_level').annotate(total=Count('id'))
    }
    rows = [
        {
            'label': 'Недостаточно данных',
            'value': counts.get(ActivityAlert.RISK_INSUFFICIENT_DATA, 0),
        },
        {'label': 'Низкий', 'value': counts.get(ActivityAlert.RISK_LOW, 0)},
        {'label': 'Средний', 'value': counts.get(ActivityAlert.RISK_MEDIUM, 0)},
        {'label': 'Высокий', 'value': counts.get(ActivityAlert.RISK_HIGH, 0)},
    ]

    return build_bar_chart(rows)


def get_validation_chart(organization):
    rows = [
        {
            'label': 'Подтверждённые случаи',
            'value': get_confirmed_alerts_queryset(organization).count(),
        },
        {
            'label': 'Ложные срабатывания',
            'value': get_false_alerts_queryset(organization).count(),
        },
    ]

    return build_bar_chart(rows)


def get_organization_dashboard_context(organization):
    subscription = get_or_create_subscription(organization)

    return {
        'summary': {
            'branches': organization.branches.filter(is_active=True).count(),
            'sports': organization.organization_sports.filter(is_active=True).count(),
            'groups': organization.groups.filter(is_active=True).count(),
            'athletes': organization.students.filter(
                status=Student.STATUS_ACTIVE,
            ).count(),
            'coaches': get_coach_queryset(organization).count(),
            'sessions': organization.training_sessions.count(),
            'open_alerts': organization.activity_alerts.filter(
                status=ActivityAlert.STATUS_OPEN,
            ).count(),
        },
        'branches': organization.branches.filter(is_active=True)[:8],
        'sports': organization.organization_sports.select_related('sport')[:8],
        'groups': (
            organization.groups
            .select_related('branch', 'organization_sport', 'coach')
            .prefetch_related('athlete_memberships')[:8]
        ),
        'athletes': (
            organization.students
            .select_related('group', 'group__organization_sport')
            .order_by('-total_points')[:8]
        ),
        'coaches': get_coach_queryset(organization)[:8],
        'sessions': (
            organization.training_sessions
            .select_related('group', 'coach')
            .order_by('-scheduled_at')[:8]
        ),
        'alerts': get_attention_alerts(organization)[:5],
        'charts': get_organization_charts(organization),
        'subscription': subscription,
        'limit_usage': get_limit_usage(organization),
    }


def get_organization_charts(organization):
    return {
        'attendance': get_attendance_chart(organization),
        'points': get_points_chart(organization),
        'achievements': get_achievement_chart(organization),
        'alerts': get_alert_chart(organization),
        'validation': get_validation_chart(organization),
    }


def get_coach_groups(organization, coach):
    return (
        Group.objects
        .filter(
            Q(coach=coach) | Q(additional_trainers=coach),
            organization=organization,
            is_active=True,
        )
        .select_related('branch', 'organization_sport', 'organization_sport__sport')
        .prefetch_related('students', 'athlete_memberships')
        .distinct()
    )


def get_coach_dashboard_context(organization, coach):
    groups = get_coach_groups(organization, coach)
    group_ids = list(groups.values_list('id', flat=True))
    today = timezone.localdate()
    today_sessions = (
        TrainingSession.objects
        .filter(
            organization=organization,
            group_id__in=group_ids,
            scheduled_at__date=today,
        )
        .select_related('group', 'coach')
        .order_by('scheduled_at')
    )
    attention_alerts = (
        get_attention_alerts(organization)
        .filter(group_id__in=group_ids)
        .select_related('athlete', 'group', 'sport')[:5]
    )
    achievements = (
        StudentAchievement.objects
        .filter(
            organization=organization,
            student__group_id__in=group_ids,
        )
        .select_related('student', 'achievement', 'awarded_by')
        .order_by('-awarded_at')[:6]
    )

    return {
        'groups': groups,
        'today_sessions': today_sessions,
        'attention_alerts': attention_alerts,
        'latest_achievements': achievements,
        'quick_groups': groups[:6],
        'summary': {
            'today_sessions': today_sessions.count(),
            'groups': groups.count(),
            'open_alerts': attention_alerts.count(),
        },
    }


def get_student_dashboard_context(student):
    point_events = student.point_events.select_related('coach')[:20]
    achievements = student.student_achievements.select_related(
        'achievement',
        'awarded_by',
    )

    return {
        'attendance_chart': get_attendance_chart(
            student.organization,
            Attendance.objects.filter(
                athlete=student,
                session__organization=student.organization,
            ),
        ),
        'points_chart': get_points_chart(
            student.organization,
            PointEvent.objects.filter(
                organization=student.organization,
            ).filter(Q(athlete=student) | Q(student=student)),
        ),
        'achievement_chart': get_achievement_chart(
            student.organization,
            StudentAchievement.objects.filter(
                organization=student.organization,
                student=student,
            ),
        ),
        'attendance_summary': get_athlete_attendance_summary(student),
        'rank_info': get_rank_info(student.total_points),
        'point_events': point_events,
        'achievements': achievements,
    }


def get_parent_dashboard_context(organization, user):
    linked_children = Student.objects.none()

    return {
        'linked_children': linked_children,
        'attendance_chart': [],
        'points_chart': [],
        'achievement_chart': [],
        'notifications': [],
    }


def get_attention_alerts(organization):
    return (
        ActivityAlert.objects
        .filter(organization=organization)
        .select_related(
            'athlete',
            'athlete__group',
            'group',
            'group__branch',
            'group__coach',
            'sport',
            'resolved_by',
        )
        .order_by('-created_at')
    )


def filter_attention_alerts(organization, filters):
    queryset = get_attention_alerts(organization)
    period_start = get_period_start(filters.get('period'))

    if filters.get('branch'):
        queryset = queryset.filter(group__branch_id=filters['branch'])

    if filters.get('sport'):
        queryset = queryset.filter(sport_id=filters['sport'])

    if filters.get('group'):
        queryset = queryset.filter(group_id=filters['group'])

    if filters.get('trainer'):
        queryset = queryset.filter(group__coach_id=filters['trainer'])

    if filters.get('risk'):
        queryset = queryset.filter(risk_level=filters['risk'])

    if filters.get('status'):
        queryset = queryset.filter(status=filters['status'])

    if period_start:
        queryset = queryset.filter(created_at__gte=period_start)

    return queryset


def get_attention_filter_options(organization):
    return {
        'branches': organization.branches.filter(is_active=True),
        'sports': organization.organization_sports.select_related('sport'),
        'groups': organization.groups.filter(is_active=True),
        'trainers': get_coach_queryset(organization),
        'risks': ActivityAlert.RISK_CHOICES,
        'statuses': ActivityAlert.STATUS_CHOICES,
        'periods': [
            ('30', '30 дней'),
            ('60', '60 дней'),
            ('90', '90 дней'),
            ('all', 'Всё время'),
        ],
    }


def format_metric(value):
    if value is None:
        return '—'

    return value


def build_alert_cards(alerts):
    cards = []

    for alert in alerts:
        metrics = alert.metrics_snapshot or {}
        cards.append(
            {
                'alert': alert,
                'attendance_previous': format_metric(
                    metrics.get('attendance_previous_30d'),
                ),
                'attendance_current': format_metric(
                    metrics.get('attendance_current_30d'),
                ),
                'points_previous': format_metric(metrics.get('points_previous_30d')),
                'points_current': format_metric(metrics.get('points_current_30d')),
                'days_since_activity': format_metric(
                    metrics.get('days_since_last_activity'),
                ),
                'triggered_rules': metrics.get('triggered_rules', []),
            }
        )

    return cards


def get_attention_page_context(organization, filters):
    alerts = filter_attention_alerts(organization, filters)

    return {
        'filters': filters,
        'filter_options': get_attention_filter_options(organization),
        'alert_cards': build_alert_cards(alerts),
        'charts': {
            'alerts': get_alert_chart(organization, alerts),
            'validation': get_validation_chart(organization),
        },
    }
