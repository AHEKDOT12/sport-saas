from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Prefetch, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone

from organizations.models import Organization, OrganizationMember
from organizations.audit import log_audit_event
from organizations.models import AuditLog
from organizations.services import ensure_limit_available

from .models import (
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
from .sport_services import (
    build_student_sport_data,
    get_student_belt,
    get_student_sport_level,
    update_student_sport_data,
)


RANKS = [
    {
        'name': 'Бронза',
        'min_points': 0,
        'max_points': 199,
    },
    {
        'name': 'Серебро',
        'min_points': 200,
        'max_points': 499,
    },
    {
        'name': 'Золото',
        'min_points': 500,
        'max_points': 899,
    },
    {
        'name': 'Платина',
        'min_points': 900,
        'max_points': 1399,
    },
    {
        'name': 'Алмаз',
        'min_points': 1400,
        'max_points': 1999,
    },
    {
        'name': 'Мастер',
        'min_points': 2000,
        'max_points': 2999,
    },
    {
        'name': 'Легенда',
        'min_points': 3000,
        'max_points': None,
    },
]

COACH_ORGANIZATION_ROLES = (
    OrganizationMember.ROLE_OWNER,
    OrganizationMember.ROLE_ADMIN,
    OrganizationMember.ROLE_COACH,
    OrganizationMember.ROLE_ASSISTANT_COACH,
)

STUDENT_ORGANIZATION_ROLES = (
    OrganizationMember.ROLE_ATHLETE,
)


def get_default_organization_for_user(user):
    if not user.is_authenticated:
        return None

    membership = (
        OrganizationMember.objects
        .filter(user=user, organization__is_active=True, is_active=True)
        .select_related('organization')
        .order_by('organization__name', 'id')
        .first()
    )

    if membership is not None:
        return membership.organization

    profile = getattr(user, 'profile', None)

    if profile is not None and profile.organization_id:
        return profile.organization

    return None


def get_organization_for_member_or_404(user, organization_slug, roles=None):
    if organization_slug is None:
        organization = get_default_organization_for_user(user)

        if organization is None:
            raise Http404
    else:
        organization = get_object_or_404(
            Organization,
            slug=organization_slug,
            is_active=True,
        )

    membership = (
        OrganizationMember.objects
        .filter(
            organization=organization,
            user=user,
            is_active=True,
        )
        .first()
    )

    if membership is None:
        raise Http404

    if roles and not membership.has_role(roles):
        raise PermissionDenied

    return organization


def get_coach_organization_or_404(user, organization_slug):
    return get_organization_for_member_or_404(
        user,
        organization_slug,
        COACH_ORGANIZATION_ROLES,
    )


def get_student_organization_or_404(user, organization_slug):
    return get_organization_for_member_or_404(
        user,
        organization_slug,
        STUDENT_ORGANIZATION_ROLES,
    )


def get_coach_group_or_404(user, organization, group_id, queryset=None):
    queryset = queryset or Group.objects

    return get_object_or_404(
        queryset.filter(
            Q(coach=user) | Q(additional_trainers=user),
            id=group_id,
            organization=organization,
            is_active=True,
            organization_sport__organization=organization,
        ).distinct(),
    )


def get_coach_student_or_404(user, organization, student_id, queryset=None):
    queryset = queryset or Student.objects

    return get_object_or_404(
        queryset.filter(
            Q(group__coach=user) | Q(group__additional_trainers=user),
            id=student_id,
            organization=organization,
            group__organization=organization,
        ).exclude(status=Student.STATUS_ARCHIVED).distinct(),
    )


def get_coach_point_event_or_404(user, organization, event_id, queryset=None):
    queryset = queryset or PointEvent.objects

    return get_object_or_404(
        queryset.filter(
            Q(athlete__group__coach=user)
            | Q(athlete__group__additional_trainers=user)
            | Q(student__group__coach=user)
            | Q(student__group__additional_trainers=user),
            id=event_id,
            organization=organization,
        ).distinct(),
    )


def get_coach_student_achievement_or_404(
    user,
    organization,
    student_achievement_id,
    queryset=None,
):
    queryset = queryset or StudentAchievement.objects

    return get_object_or_404(
        queryset.filter(
            Q(student__group__coach=user)
            | Q(student__group__additional_trainers=user),
            id=student_achievement_id,
            organization=organization,
            student__organization=organization,
            student__group__organization=organization,
        ).distinct(),
    )


def get_coach_training_session_or_404(
    user,
    organization,
    session_id,
    queryset=None,
):
    queryset = queryset or TrainingSession.objects

    return get_object_or_404(
        queryset.filter(
            Q(group__coach=user) | Q(group__additional_trainers=user),
            id=session_id,
            organization=organization,
            group__organization=organization,
        ).distinct(),
    )


def validate_group_coach_access(group, coach, organization):
    if group.organization_id != organization.id:
        raise Http404

    if not (
        group.coach_id == coach.id
        or group.additional_trainers.filter(id=coach.id).exists()
    ):
        raise PermissionDenied


def validate_session_scope(session):
    if session.group.organization_id != session.organization_id:
        raise PermissionDenied


def validate_athlete_group_membership(athlete, group):
    if athlete.organization_id != group.organization_id:
        raise PermissionDenied

    is_active_member = AthleteGroupMembership.objects.filter(
        athlete=athlete,
        group=group,
        is_active=True,
    ).exists()

    if not is_active_member:
        raise PermissionDenied


def create_training_session(organization, coach, cleaned_data):
    group = cleaned_data['group']
    validate_group_coach_access(group, coach, organization)

    return TrainingSession.objects.create(
        organization=organization,
        group=group,
        coach=coach,
        scheduled_at=cleaned_data['scheduled_at'],
        duration_minutes=cleaned_data['duration_minutes'],
        topic=cleaned_data.get('topic', ''),
        notes=cleaned_data.get('notes', ''),
        status=cleaned_data.get(
            'status',
            TrainingSession.STATUS_SCHEDULED,
        ),
    )


def update_training_session(session, coach, cleaned_data):
    group = cleaned_data['group']
    validate_group_coach_access(group, coach, session.organization)

    session.group = group
    session.coach = coach
    session.organization = group.organization
    session.scheduled_at = cleaned_data['scheduled_at']
    session.duration_minutes = cleaned_data['duration_minutes']
    session.topic = cleaned_data.get('topic', '')
    session.notes = cleaned_data.get('notes', '')
    session.status = cleaned_data['status']
    session.save()

    return session


def cancel_training_session(session):
    validate_session_scope(session)
    session.status = TrainingSession.STATUS_CANCELLED
    session.save(update_fields=['status'])

    return session


def get_session_attendance_athletes(session):
    attendance_queryset = Attendance.objects.filter(
        session=session,
    ).select_related('marked_by')

    athletes = list(
        Student.objects
        .filter(
            organization=session.organization,
            group_memberships__group=session.group,
            group_memberships__is_active=True,
        )
        .prefetch_related(
            Prefetch(
                'attendances',
                queryset=attendance_queryset,
                to_attr='current_session_attendances',
            )
        )
        .distinct()
        .order_by('first_name', 'last_name')
    )

    for athlete in athletes:
        attendances = athlete.current_session_attendances
        athlete.session_attendance = attendances[0] if attendances else None

    return athletes


def save_session_attendance(session, coach, attendance_updates):
    validate_session_scope(session)
    now = timezone.now()

    with transaction.atomic():
        for update in attendance_updates:
            athlete = update['athlete']
            validate_athlete_group_membership(athlete, session.group)

            attendance, created = Attendance.objects.get_or_create(
                session=session,
                athlete=athlete,
                defaults={
                    'status': update['status'],
                    'comment': update.get('comment', ''),
                    'marked_by': coach,
                    'marked_at': now,
                },
            )

            if created:
                log_audit_event(
                    AuditLog.EVENT_ATTENDANCE_CHANGED,
                    organization=session.organization,
                    actor=coach,
                    target=attendance,
                    metadata={
                        'athlete_id': athlete.id,
                        'status': attendance.status,
                        'created': True,
                    },
                )
                continue

            previous_status = attendance.status
            attendance.status = update['status']
            attendance.comment = update.get('comment', '')
            attendance.marked_by = coach
            attendance.marked_at = now
            attendance.save(
                update_fields=[
                    'status',
                    'comment',
                    'marked_by',
                    'marked_at',
                ]
            )
            if previous_status != attendance.status:
                log_audit_event(
                    AuditLog.EVENT_ATTENDANCE_CHANGED,
                    organization=session.organization,
                    actor=coach,
                    target=attendance,
                    metadata={
                        'athlete_id': athlete.id,
                        'previous_status': previous_status,
                        'status': attendance.status,
                        'created': False,
                    },
                )

    return session


def summarize_attendance(attendance_queryset):
    counts = {
        Attendance.STATUS_PRESENT: 0,
        Attendance.STATUS_ABSENT: 0,
        Attendance.STATUS_EXCUSED: 0,
        Attendance.STATUS_LATE: 0,
        Attendance.STATUS_EXEMPT: 0,
        Attendance.STATUS_UNMARKED: 0,
    }

    for row in attendance_queryset.values('status').annotate(total=Count('id')):
        counts[row['status']] = row['total']

    attended_count = (
        counts[Attendance.STATUS_PRESENT]
        + counts[Attendance.STATUS_LATE]
    )
    considered_count = attended_count + counts[Attendance.STATUS_ABSENT]

    if considered_count:
        attendance_percent = round(attended_count / considered_count * 100)
    else:
        attendance_percent = 0

    return {
        'present': counts[Attendance.STATUS_PRESENT],
        'late': counts[Attendance.STATUS_LATE],
        'absent': counts[Attendance.STATUS_ABSENT],
        'excused': counts[Attendance.STATUS_EXCUSED],
        'exempt': counts[Attendance.STATUS_EXEMPT],
        'unmarked': counts[Attendance.STATUS_UNMARKED],
        'attended_count': attended_count,
        'considered_count': considered_count,
        'unexplained_absences': counts[Attendance.STATUS_ABSENT],
        'attendance_percent': attendance_percent,
    }


def get_session_attendance_summary(session):
    return summarize_attendance(
        Attendance.objects.filter(
            session=session,
            athlete__organization=session.organization,
        )
    )


def get_group_attendance_summary(group):
    return summarize_attendance(
        Attendance.objects.filter(
            session__group=group,
            session__organization=group.organization,
            session__status=TrainingSession.STATUS_COMPLETED,
            athlete__organization=group.organization,
        )
    )


def get_athlete_attendance_summary(athlete):
    return summarize_attendance(
        Attendance.objects.filter(
            athlete=athlete,
            session__organization=athlete.organization,
            session__status=TrainingSession.STATUS_COMPLETED,
        )
    )


def create_student_for_group(group, cleaned_data):
    ensure_limit_available(group.organization, 'athletes')

    user = None

    if cleaned_data.get('username'):
        user = User.objects.create_user(
            username=cleaned_data['username'],
            password=cleaned_data['password'],
            first_name=cleaned_data['first_name'],
            last_name=cleaned_data['last_name'],
        )

        Profile.objects.create(
            user=user,
            role=Profile.ROLE_STUDENT,
            organization=group.organization,
        )

        OrganizationMember.objects.create(
            organization=group.organization,
            user=user,
            role=OrganizationMember.ROLE_ATHLETE,
            invited_by=group.coach,
        )

    student = Student.objects.create(
        user=user,
        group=group,
        organization=group.organization,
        first_name=cleaned_data['first_name'],
        last_name=cleaned_data['last_name'],
        age=cleaned_data['age'],
        birth_date=cleaned_data.get('birth_date'),
        gender=cleaned_data.get('gender', ''),
        notes=cleaned_data.get('notes', ''),
        emergency_contact=cleaned_data.get('emergency_contact', ''),
        medical_restrictions=cleaned_data.get('medical_restrictions', ''),
        belt=get_student_belt(group, cleaned_data),
        sport_level=get_student_sport_level(group, cleaned_data),
        sport_data=build_student_sport_data(group, cleaned_data),
        total_points=0,
    )

    AthleteGroupMembership.objects.create(
        athlete=student,
        group=group,
        joined_at=student.joined_at,
        is_active=True,
    )

    return student


def sync_student_user_name(student):
    if student.user is None:
        return

    student.user.first_name = student.first_name
    student.user.last_name = student.last_name
    student.user.save(update_fields=['first_name', 'last_name'])


def update_student_from_form(student, form):
    student = form.save()
    update_student_sport_data(student, form.cleaned_data)
    sync_student_user_name(student)

    return student


def get_point_rule_queryset_for_athlete(student):
    organization_sport = student.group.organization_sport

    return PointRule.objects.filter(
        organization=student.organization,
        is_active=True,
    ).filter(
        Q(organization_sport=organization_sport)
        | Q(sport=organization_sport.sport)
        | Q(organization_sport__isnull=True, sport__isnull=True)
    )


def apply_point_rule_to_event(point_event):
    if point_event.point_rule_id:
        point_event.points = point_event.point_rule.points
        point_event.category = point_event.point_rule.category
        point_event.importance = point_event.point_rule.importance

    return point_event


def create_point_event(student, coach, cleaned_data):
    point_rule = cleaned_data.get('point_rule')
    training_session = cleaned_data.get('training_session')
    group = training_session.group if training_session else student.group

    if group.organization_id != student.organization_id:
        raise PermissionDenied

    validate_athlete_group_membership(student, group)

    if point_rule is not None and point_rule.organization_id != student.organization_id:
        raise PermissionDenied

    if training_session is not None:
        if training_session.organization_id != student.organization_id:
            raise PermissionDenied

        if training_session.group_id != group.id:
            raise PermissionDenied

    point_event = PointEvent.objects.create(
        student=student,
        athlete=student,
        group=group,
        training_session=training_session,
        point_rule=point_rule,
        coach=coach,
        created_by=coach,
        organization=student.organization,
        points=cleaned_data['points'],
        category=cleaned_data.get('category', PointRule.CATEGORY_OTHER),
        importance=cleaned_data.get(
            'importance',
            PointRule.IMPORTANCE_MEDIUM,
        ),
        comment=cleaned_data['comment'],
    )
    apply_point_rule_to_event(point_event)
    point_event.save()
    recalculate_student_points(student)
    log_audit_event(
        AuditLog.EVENT_POINTS_AWARDED,
        organization=student.organization,
        actor=coach,
        target=point_event,
        metadata={
            'athlete_id': student.id,
            'points': point_event.points,
            'category': point_event.category,
            'importance': point_event.importance,
        },
    )

    return point_event


def update_point_event(point_event, form):
    old_student = point_event.athlete or point_event.student
    point_event = form.save(commit=False)
    athlete = point_event.athlete or point_event.student
    point_event.organization = athlete.organization
    point_event.student = athlete
    point_event.athlete = athlete
    point_event.group = (
        point_event.training_session.group
        if point_event.training_session_id
        else athlete.group
    )
    point_event.coach = point_event.created_by or point_event.coach
    point_event.created_by = point_event.created_by or point_event.coach
    apply_point_rule_to_event(point_event)
    point_event.save()
    recalculate_student_points(old_student)
    recalculate_student_points(athlete)

    return point_event


def delete_point_event(point_event):
    student = point_event.athlete or point_event.student
    log_audit_event(
        AuditLog.EVENT_POINTS_CANCELLED,
        organization=point_event.organization,
        actor=point_event.created_by or point_event.coach,
        target=point_event,
        metadata={
            'athlete_id': student.id,
            'points': point_event.points,
            'comment': point_event.comment,
        },
    )
    point_event.delete()
    recalculate_student_points(student)

    return student


def award_student_achievement(
    student,
    achievement,
    awarded_by,
    coach_comment='',
):
    organization_sport = student.group.organization_sport

    if achievement.organization_id not in (None, student.organization_id):
        raise PermissionDenied

    if achievement.organization_sport_id not in (None, organization_sport.id):
        raise PermissionDenied

    if achievement.sport_id not in (None, organization_sport.sport_id):
        raise PermissionDenied

    student_achievement = StudentAchievement.objects.create(
        student=student,
        achievement=achievement,
        organization=student.organization,
        awarded_by=awarded_by,
        importance=achievement.importance,
        coach_comment=coach_comment,
    )
    log_audit_event(
        AuditLog.EVENT_ACHIEVEMENT_AWARDED,
        organization=student.organization,
        actor=awarded_by,
        target=student_achievement,
        metadata={
            'athlete_id': student.id,
            'achievement_id': achievement.id,
            'importance': student_achievement.importance,
        },
    )

    return student_achievement


def get_rank_info(total_points):
    current_rank = RANKS[0]
    next_rank = None

    for index, rank in enumerate(RANKS):
        max_points = rank['max_points']

        if max_points is None or total_points <= max_points:
            current_rank = rank

            if index + 1 < len(RANKS):
                next_rank = RANKS[index + 1]

            break

    if next_rank is None:
        return {
            'name': current_rank['name'],
            'next_rank': None,
            'points_to_next': 0,
            'progress_percent': 100,
        }

    current_min = current_rank['min_points']
    next_min = next_rank['min_points']
    rank_range = next_min - current_min
    points_inside_rank = total_points - current_min

    progress_percent = int((points_inside_rank / rank_range) * 100)
    progress_percent = max(0, min(progress_percent, 100))

    return {
        'name': current_rank['name'],
        'next_rank': next_rank['name'],
        'points_to_next': next_min - total_points,
        'progress_percent': progress_percent,
    }


def recalculate_student_points(student):
    total_points = PointEvent.objects.filter(
        Q(athlete=student) | Q(student=student),
    ).distinct().aggregate(
        total=Sum('points')
    )['total'] or 0

    student.total_points = total_points
    student.save(update_fields=['total_points'])

    return total_points


def get_group_rating(group):
    return Student.objects.filter(
        group_memberships__group=group,
        group_memberships__is_active=True,
    ).select_related(
        'user',
        'group',
        'group__organization_sport',
        'group__organization_sport__sport',
    ).distinct().order_by(
        '-total_points',
        'first_name',
        'last_name',
    )


def get_group_students_by_name(group):
    return Student.objects.filter(
        group_memberships__group=group,
        group_memberships__is_active=True,
    ).select_related(
        'user',
        'group',
        'group__organization_sport',
        'group__organization_sport__sport',
    ).distinct().order_by(
        'first_name',
        'last_name',
    )


def get_student_place(student):
    better_students_count = Student.objects.filter(
        group_memberships__group=student.group,
        group_memberships__is_active=True,
        total_points__gt=student.total_points
    ).count()

    return better_students_count + 1
