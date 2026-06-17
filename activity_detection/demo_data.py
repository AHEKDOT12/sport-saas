from datetime import timedelta

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from dojo.models import (
    Achievement,
    Attendance,
    AthleteGroupMembership,
    Group,
    PointEvent,
    PointRule,
    Profile,
    Student,
    StudentAchievement,
    TrainingSession,
)
from organizations.models import (
    Branch,
    Organization,
    OrganizationMember,
    OrganizationSport,
    Sport,
    SubscriptionPlan,
)
from organizations.services import switch_subscription_plan

from .services import generate_activity_alerts


DEMO_PREFIX = '[DEMO]'

SPORTS = (
    (Sport.CODE_JUDO, '\u0414\u0437\u044e\u0434\u043e'),
    (Sport.CODE_SWIMMING, '\u041f\u043b\u0430\u0432\u0430\u043d\u0438\u0435'),
    (
        Sport.CODE_GYMNASTICS,
        '\u0421\u043f\u043e\u0440\u0442\u0438\u0432\u043d\u0430\u044f '
        '\u0433\u0438\u043c\u043d\u0430\u0441\u0442\u0438\u043a\u0430',
    ),
    (Sport.CODE_FOOTBALL, '\u0424\u0443\u0442\u0431\u043e\u043b'),
)

SPORT_DATA = {
    Sport.CODE_JUDO: (
        Student.BELT_WHITE,
        {'sport_level': Student.BELT_WHITE},
    ),
    Sport.CODE_SWIMMING: (
        '',
        {
            'style': '\u041a\u0440\u043e\u043b\u044c',
            'distance': 100,
            'time': '01:30.00',
        },
    ),
    Sport.CODE_GYMNASTICS: (
        '',
        {
            'element': '\u041c\u043e\u0441\u0442',
            'difficulty': 'A',
            'score': '8.5',
        },
    ),
    Sport.CODE_FOOTBALL: (
        '',
        {
            'position': '\u041f\u043e\u043b\u0443\u0437\u0430\u0449\u0438\u0442\u043d\u0438\u043a',
            'goals': 0,
            'assists': 0,
            'minutes': 0,
        },
    ),
}


def get_or_create_demo_user(username, email, first_name, last_name):
    user, created = User.objects.get_or_create(
        username=username,
        defaults={
            'email': email,
            'first_name': first_name,
            'last_name': last_name,
        },
    )

    if created:
        user.set_password('demo-password-123')
        user.save(update_fields=['password'])

    return user


def ensure_profile(user, role, organization):
    Profile.objects.get_or_create(
        user=user,
        defaults={
            'role': role,
            'organization': organization,
        },
    )


def ensure_member(user, role, organization, invited_by=None):
    OrganizationMember.objects.update_or_create(
        organization=organization,
        user=user,
        defaults={
            'role': role,
            'is_active': True,
            'invited_by': invited_by,
        },
    )


def get_or_create_demo_organization(name, slug):
    owner = get_or_create_demo_user(
        username=f'demo_{slug}_owner',
        email=f'owner@{slug}.demo.local',
        first_name=f'{DEMO_PREFIX} Owner',
        last_name=name,
    )
    organization, created = Organization.objects.get_or_create(
        slug=slug,
        defaults={
            'name': name,
            'owner': owner,
            'contact_email': f'contact@{slug}.demo.local',
            'branding_settings': {
                'is_demo': True,
                'demo_marker': DEMO_PREFIX,
            },
        },
    )
    organization.name = name
    organization.owner = owner
    organization.branding_settings = {
        **(organization.branding_settings or {}),
        'is_demo': True,
        'demo_marker': DEMO_PREFIX,
    }
    organization.save(update_fields=['name', 'owner', 'branding_settings'])

    ensure_profile(owner, Profile.ROLE_COACH, organization)
    ensure_member(owner, OrganizationMember.ROLE_OWNER, organization)

    club_plan = SubscriptionPlan.objects.filter(
        code=SubscriptionPlan.CODE_CLUB,
    ).first()

    if club_plan is not None:
        switch_subscription_plan(organization, club_plan)

    return organization, owner


def ensure_sports(organization, count):
    organization_sports = []

    for code, name in SPORTS[:count]:
        sport, created = Sport.objects.get_or_create(
            code=code,
            defaults={'name': name, 'is_active': True},
        )
        organization_sport, created = OrganizationSport.objects.get_or_create(
            organization=organization,
            sport=sport,
            defaults={
                'name': f'{DEMO_PREFIX} {name}',
                'is_active': True,
            },
        )
        if not organization_sport.name.startswith(DEMO_PREFIX):
            organization_sport.name = f'{DEMO_PREFIX} {organization_sport.name}'
            organization_sport.save(update_fields=['name'])
        organization_sports.append(organization_sport)

    return organization_sports


def ensure_branches(organization, count):
    branches = []

    for index in range(count):
        branch, created = Branch.objects.get_or_create(
            organization=organization,
            name=f'{DEMO_PREFIX} Branch {index + 1}',
            defaults={
                'address': f'{DEMO_PREFIX} Demo address {index + 1}',
                'is_active': True,
            },
        )
        branches.append(branch)

    return branches


def ensure_coaches(organization, owner, count):
    coaches = [owner]

    for index in range(1, count):
        user = get_or_create_demo_user(
            username=f'demo_{organization.slug}_coach_{index}',
            email=f'coach{index}@{organization.slug}.demo.local',
            first_name=f'{DEMO_PREFIX} Coach',
            last_name=str(index),
        )
        ensure_profile(user, Profile.ROLE_COACH, organization)
        ensure_member(user, OrganizationMember.ROLE_COACH, organization, owner)
        coaches.append(user)

    return coaches


def ensure_groups(organization, organization_sports, branches, coaches, count):
    groups = []

    for index in range(count):
        group, created = Group.objects.get_or_create(
            organization=organization,
            name=f'{DEMO_PREFIX} Group {index + 1}',
            defaults={
                'branch': branches[index % len(branches)],
                'organization_sport': organization_sports[
                    index % len(organization_sports)
                ],
                'coach': coaches[index % len(coaches)],
                'age_category': f'{DEMO_PREFIX} 10-15',
                'schedule': f'{DEMO_PREFIX} Mon/Wed/Fri',
                'participant_limit': 20,
                'is_active': True,
            },
        )
        groups.append(group)

    return groups


def ensure_point_rules(organization, organization_sports):
    rules = {}

    for organization_sport in organization_sports:
        rule, created = PointRule.objects.get_or_create(
            organization=organization,
            organization_sport=organization_sport,
            name=f'{DEMO_PREFIX} Activity',
            defaults={
                'sport': organization_sport.sport,
                'description': f'{DEMO_PREFIX} Demo activity points',
                'points': 20,
                'category': PointRule.CATEGORY_TECHNIQUE,
                'importance': PointRule.IMPORTANCE_MEDIUM,
                'is_active': True,
                'is_default': True,
            },
        )
        rules[organization_sport.id] = rule

    return rules


def ensure_achievements(organization, organization_sports):
    achievements = {}

    for organization_sport in organization_sports:
        achievement, created = Achievement.objects.get_or_create(
            organization=organization,
            organization_sport=organization_sport,
            title=f'{DEMO_PREFIX} Progress {organization_sport.sport.code}',
            defaults={
                'sport': organization_sport.sport,
                'description': f'{DEMO_PREFIX} Demo achievement',
                'icon': '*',
                'importance': PointRule.IMPORTANCE_MEDIUM,
            },
        )
        achievements[organization_sport.id] = achievement

    return achievements


def get_sport_data(group):
    return SPORT_DATA.get(
        group.organization_sport.sport.code,
        ('', {}),
    )


def ensure_athletes(organization, groups, total_count, now):
    existing_count = organization.students.filter(
        notes__contains=DEMO_PREFIX,
    ).count()

    for index in range(existing_count, total_count):
        group = groups[index % len(groups)]
        username = f'demo_{organization.slug}_athlete_{index + 1}'
        user = get_or_create_demo_user(
            username=username,
            email=f'athlete{index + 1}@{organization.slug}.demo.local',
            first_name=f'{DEMO_PREFIX} Athlete',
            last_name=str(index + 1),
        )
        ensure_profile(user, Profile.ROLE_STUDENT, organization)
        ensure_member(user, OrganizationMember.ROLE_ATHLETE, organization)
        sport_level, sport_data = get_sport_data(group)
        athlete, created = Student.objects.get_or_create(
            user=user,
            defaults={
                'group': group,
                'organization': organization,
                'first_name': f'{DEMO_PREFIX} Athlete',
                'last_name': str(index + 1),
                'age': 8 + index % 12,
                'birth_date': None,
                'joined_at': now - timedelta(days=150 + index % 30),
                'notes': f'{DEMO_PREFIX} generated demo athlete',
                'emergency_contact': f'{DEMO_PREFIX} demo contact',
                'medical_restrictions': f'{DEMO_PREFIX} demo restricted data',
                'status': Student.STATUS_ACTIVE,
                'sport_level': sport_level,
                'sport_data': sport_data,
                'belt': sport_level or Student.BELT_WHITE,
            },
        )
        AthleteGroupMembership.objects.get_or_create(
            athlete=athlete,
            group=group,
            defaults={'is_active': True},
        )

    return list(
        organization.students
        .filter(notes__contains=DEMO_PREFIX)
        .select_related('group', 'group__organization_sport', 'group__coach')
    )


def get_pattern(index):
    return ('stable', 'gradual_decline', 'sharp_decline', 'excused')[index % 4]


def get_attendance_status(pattern, days_ago, session_number):
    in_current_period = days_ago <= 30

    if pattern == 'stable':
        return (
            Attendance.STATUS_LATE
            if session_number % 8 == 0
            else Attendance.STATUS_PRESENT
        )

    if pattern == 'gradual_decline':
        if in_current_period and session_number % 3 == 0:
            return Attendance.STATUS_ABSENT

        return Attendance.STATUS_PRESENT

    if pattern == 'sharp_decline':
        if in_current_period:
            return Attendance.STATUS_ABSENT

        return Attendance.STATUS_PRESENT

    if in_current_period and session_number % 2 == 0:
        return Attendance.STATUS_EXCUSED

    if in_current_period and session_number % 3 == 0:
        return Attendance.STATUS_EXEMPT

    return Attendance.STATUS_PRESENT


def ensure_sessions(organization, now):
    sessions_by_group = {}
    base_time = now.replace(hour=18, minute=0, second=0, microsecond=0)

    for group in organization.groups.filter(name__contains=DEMO_PREFIX):
        sessions = []

        for session_number, days_ago in enumerate(range(150, 0, -7), start=1):
            scheduled_at = base_time - timedelta(days=days_ago)
            session, created = TrainingSession.objects.get_or_create(
                organization=organization,
                group=group,
                scheduled_at=scheduled_at,
                defaults={
                    'coach': group.coach,
                    'duration_minutes': 60,
                    'topic': f'{DEMO_PREFIX} Demo training',
                    'notes': f'{DEMO_PREFIX} generated history',
                    'status': TrainingSession.STATUS_COMPLETED,
                },
            )
            sessions.append((session_number, days_ago, session))

        sessions_by_group[group.id] = sessions

    return sessions_by_group


def create_history(organization, athletes, rules, achievements, now):
    sessions_by_group = ensure_sessions(organization, now)

    for index, athlete in enumerate(athletes):
        pattern = get_pattern(index)
        group_sessions = sessions_by_group.get(athlete.group_id, [])
        rule = rules[athlete.group.organization_sport_id]
        achievement = achievements[athlete.group.organization_sport_id]

        for session_number, days_ago, session in group_sessions:
            Attendance.objects.get_or_create(
                session=session,
                athlete=athlete,
                defaults={
                    'status': get_attendance_status(
                        pattern,
                        days_ago,
                        session_number,
                    ),
                    'marked_by': session.coach,
                    'marked_at': session.scheduled_at,
                    'comment': f'{DEMO_PREFIX} generated attendance',
                },
            )

        previous_points = 80 if pattern == 'sharp_decline' else 30
        current_points = {
            'stable': 30,
            'gradual_decline': 15,
            'sharp_decline': 5,
            'excused': 20,
        }[pattern]

        create_point_event(
            athlete,
            rule,
            now - timedelta(days=75),
            previous_points,
            'previous',
        )
        create_point_event(
            athlete,
            rule,
            now - timedelta(days=12),
            current_points,
            'current',
        )

        achievement_days = {
            'stable': 15,
            'excused': 15,
            'gradual_decline': 45,
            'sharp_decline': 70,
        }[pattern]
        create_student_achievement(
            athlete,
            achievement,
            now - timedelta(days=achievement_days),
        )
        refresh_total_points(athlete)


def create_point_event(athlete, rule, created_at, points, label):
    comment = f'{DEMO_PREFIX} generated points {label}'
    exists = PointEvent.objects.filter(
        athlete=athlete,
        point_rule=rule,
        comment=comment,
    ).exists()

    if exists:
        return

    event = PointEvent.objects.create(
        organization=athlete.organization,
        student=athlete,
        athlete=athlete,
        group=athlete.group,
        point_rule=rule,
        coach=athlete.group.coach,
        created_by=athlete.group.coach,
        points=points,
        category=rule.category,
        importance=rule.importance,
        comment=comment,
    )
    event.created_at = created_at
    event.save(update_fields=['created_at'])


def create_student_achievement(athlete, achievement, awarded_at):
    return StudentAchievement.objects.get_or_create(
        student=athlete,
        achievement=achievement,
        defaults={
            'organization': athlete.organization,
            'awarded_by': athlete.group.coach,
            'awarded_at': awarded_at,
            'importance': achievement.importance,
            'coach_comment': f'{DEMO_PREFIX} generated achievement',
        },
    )[0]


def refresh_total_points(athlete):
    total = PointEvent.objects.filter(
        organization=athlete.organization,
        athlete=athlete,
    ).aggregate(total=Sum('points'))['total'] or 0
    athlete.total_points = total
    athlete.save(update_fields=['total_points'])


def mark_demo_alerts(organization):
    alerts = generate_activity_alerts(organization)

    for alert in alerts:
        if not alert.title.startswith(DEMO_PREFIX):
            alert.title = f'{DEMO_PREFIX} {alert.title}'
            alert.coach_feedback = f'{DEMO_PREFIX} generated alert'
            alert.save(update_fields=['title', 'coach_feedback'])

    return alerts


@transaction.atomic
def generate_demo_organization(
    name,
    slug,
    sports_count,
    branches_count,
    coaches_count,
    groups_count,
    athletes_count,
):
    now = timezone.now().replace(second=0, microsecond=0)
    organization, owner = get_or_create_demo_organization(name, slug)
    organization_sports = ensure_sports(organization, sports_count)
    branches = ensure_branches(organization, branches_count)
    coaches = ensure_coaches(organization, owner, coaches_count)
    groups = ensure_groups(
        organization,
        organization_sports,
        branches,
        coaches,
        groups_count,
    )
    rules = ensure_point_rules(organization, organization_sports)
    achievements = ensure_achievements(organization, organization_sports)
    athletes = ensure_athletes(organization, groups, athletes_count, now)
    create_history(organization, athletes, rules, achievements, now)
    alerts = mark_demo_alerts(organization)

    return {
        'organization': organization,
        'sports': len(organization_sports),
        'branches': len(branches),
        'coaches': len(coaches),
        'groups': len(groups),
        'athletes': organization.students.filter(
            notes__contains=DEMO_PREFIX,
        ).count(),
        'alerts': len(alerts),
    }


def generate_demo_data():
    first = generate_demo_organization(
        name='\u0410\u043a\u0430\u0434\u0435\u043c\u0438\u044f '
        '\u0441\u043f\u043e\u0440\u0442\u0430 '
        '\u041e\u043b\u0438\u043c\u043f',
        slug='demo-olimp',
        sports_count=4,
        branches_count=2,
        coaches_count=6,
        groups_count=8,
        athletes_count=80,
    )
    second = generate_demo_organization(
        name='\u0421\u043f\u043e\u0440\u0442\u0438\u0432\u043d\u044b\u0439 '
        '\u043a\u043b\u0443\u0431 \u0421\u0442\u0430\u0440\u0442',
        slug='demo-start',
        sports_count=4,
        branches_count=1,
        coaches_count=3,
        groups_count=4,
        athletes_count=32,
    )

    return [first, second]
