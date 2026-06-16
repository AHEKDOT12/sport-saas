from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db.models import Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404

from organizations.models import Organization, OrganizationMember

from .models import (
    AthleteGroupMembership,
    Group,
    PointEvent,
    Profile,
    Student,
    StudentAchievement,
)
from .sport_services import (
    build_student_sport_data,
    get_student_belt,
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
        ).distinct(),
    )


def get_coach_point_event_or_404(user, organization, event_id, queryset=None):
    queryset = queryset or PointEvent.objects

    return get_object_or_404(
        queryset.filter(
            Q(student__group__coach=user)
            | Q(student__group__additional_trainers=user),
            id=event_id,
            organization=organization,
            student__organization=organization,
            student__group__organization=organization,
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


def create_student_for_group(group, cleaned_data):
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


def create_point_event(student, coach, cleaned_data):
    point_event = PointEvent.objects.create(
        student=student,
        coach=coach,
        organization=student.organization,
        points=cleaned_data['points'],
        comment=cleaned_data['comment'],
    )
    recalculate_student_points(student)

    return point_event


def update_point_event(point_event, form):
    point_event = form.save(commit=False)
    point_event.organization = point_event.student.organization
    point_event.save()
    recalculate_student_points(point_event.student)

    return point_event


def delete_point_event(point_event):
    student = point_event.student
    point_event.delete()
    recalculate_student_points(student)

    return student


def award_student_achievement(student, achievement, awarded_by):
    return StudentAchievement.objects.create(
        student=student,
        achievement=achievement,
        organization=student.organization,
        awarded_by=awarded_by,
    )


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
    total_points = student.point_events.aggregate(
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
