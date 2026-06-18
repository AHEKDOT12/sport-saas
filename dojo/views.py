from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from .decorators import coach_required, student_required
from .forms import (
    GroupForm,
    PointEventForm,
    StudentAchievementForm,
    StudentCreateForm,
    StudentPasswordChangeForm,
    StudentUpdateForm,
    StudentAvatarForm,
)
from .sport_services import get_student_sport_summary
from .models import Group, PointEvent, Profile, Student, StudentAchievement
from organizations.dashboard_services import (
    get_coach_dashboard_context,
    get_student_dashboard_context,
)
from organizations.audit import archive_group, archive_student
from .services import (
    award_student_achievement,
    create_point_event,
    create_student_for_group,
    delete_point_event,
    get_athlete_attendance_summary,
    get_coach_group_or_404,
    get_coach_organization_or_404,
    get_coach_point_event_or_404,
    get_coach_student_achievement_or_404,
    get_coach_student_or_404,
    get_default_organization_for_user,
    get_group_attendance_summary,
    get_group_rating,
    get_group_students_by_name,
    get_rank_info,
    get_student_organization_or_404,
    get_student_place,
    update_point_event,
    update_student_from_form,
)

def index(request):
    if request.user.is_authenticated and hasattr(request.user, 'profile'):
        organization = get_default_organization_for_user(request.user)

        if request.user.profile.role == 'coach':
            if organization is not None:
                return redirect(
                    'dojo:coach_dashboard',
                    organization_slug=organization.slug,
                )

        if request.user.profile.role == 'student':
            if organization is not None:
                return redirect(
                    'dojo:student_my_profile',
                    organization_slug=organization.slug,
                )

    if request.user.is_authenticated and request.user.is_superuser:
        return redirect('/admin/')

    return render(request, 'dojo/index.html')


@coach_required
def coach_dashboard(request, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    groups = Group.objects.filter(
        coach=request.user,
        organization=organization,
        is_active=True,
    ).select_related(
        'branch',
        'organization_sport',
        'organization_sport__sport',
    ).prefetch_related('students')

    return render(
        request,
        'dojo/coach_dashboard.html',
        {
            'organization': organization,
            'groups': groups,
            'coach_dashboard': get_coach_dashboard_context(
                organization,
                request.user,
            ),
        }
    )


@coach_required
def group_create(request, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )

    if request.method == 'POST':
        form = GroupForm(request.POST, organization=organization)

        if form.is_valid():
            group = form.save(commit=False)
            group.coach = request.user
            group.organization = organization
            group.save()
            form.save_m2m()

            return redirect(
                'dojo:coach_group_detail',
                organization_slug=organization.slug,
                group_id=group.id,
            )
    else:
        form = GroupForm(organization=organization)

    return render(
        request,
        'dojo/group_form.html',
        {
            'organization': organization,
            'form': form,
            'page_title': 'Создать группу',
            'button_text': 'Создать группу',
        }
    )


@coach_required
def group_edit(request, group_id, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    group = get_coach_group_or_404(
        request.user,
        organization,
        group_id,
    )

    if request.method == 'POST':
        form = GroupForm(
            request.POST,
            instance=group,
            organization=organization,
        )

        if form.is_valid():
            form.save()

            return redirect(
                'dojo:coach_group_detail',
                organization_slug=organization.slug,
                group_id=group.id,
            )
    else:
        form = GroupForm(instance=group, organization=organization)

    return render(
        request,
        'dojo/group_form.html',
        {
            'organization': organization,
            'form': form,
            'group': group,
            'page_title': 'Редактировать группу',
            'button_text': 'Сохранить изменения',
        }
    )


@coach_required
def group_delete(request, group_id, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    group = get_coach_group_or_404(
        request.user,
        organization,
        group_id,
        Group.objects.select_related(
            'branch',
            'organization_sport',
            'organization_sport__sport',
        ).prefetch_related('students'),
    )

    if request.method == 'POST':
        archive_group(group, actor=request.user)

        return redirect(
            'dojo:coach_dashboard',
            organization_slug=organization.slug,
        )

    return render(
        request,
        'dojo/group_confirm_delete.html',
        {
            'organization': organization,
            'group': group,
        }
    )


@coach_required
def coach_group_detail(request, group_id, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    group = get_coach_group_or_404(
        request.user,
        organization,
        group_id,
        Group.objects.select_related(
            'branch',
            'organization_sport',
            'organization_sport__sport',
        ).prefetch_related('students'),
    )

    active_sort = request.GET.get('sort', 'points')

    if active_sort == 'name':
        students = get_group_students_by_name(group)
    else:
        active_sort = 'points'
        students = get_group_rating(group)

    students_with_rank = []

    for student in students:
        students_with_rank.append(
            {
                'student': student,
                'rank_info': get_rank_info(student.total_points),
            }
        )

    return render(
        request,
        'dojo/coach_group_detail.html',
        {
            'organization': organization,
            'group': group,
            'students_with_rank': students_with_rank,
            'active_sort': active_sort,
            'attendance_summary': get_group_attendance_summary(group),
        }
    )


@coach_required
def student_create(request, group_id, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    group = get_coach_group_or_404(
        request.user,
        organization,
        group_id,
    )

    if request.method == 'POST':
        form = StudentCreateForm(request.POST, group=group)

        if form.is_valid():
            with transaction.atomic():
                student = create_student_for_group(group, form.cleaned_data)

            return redirect(
                'dojo:coach_student_detail',
                organization_slug=organization.slug,
                student_id=student.id,
            )
    else:
        form = StudentCreateForm(group=group)

    return render(
        request,
        'dojo/student_form.html',
        {
            'organization': organization,
            'form': form,
            'group': group,
            'page_title': 'Добавить ученика',
            'button_text': 'Создать ученика',
        }
    )


@coach_required
def coach_student_detail(request, student_id, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    student = get_coach_student_or_404(
        request.user,
        organization,
        student_id,
        Student.objects.select_related(
            'group',
            'group__organization_sport',
            'group__organization_sport__sport',
            'user',
        ),
    )

    point_events = student.point_events.select_related('coach')[:20]

    achievements = student.student_achievements.select_related(
        'achievement',
        'awarded_by',
    )

    rank_info = get_rank_info(student.total_points)
    place = get_student_place(student)
    sport_summary = get_student_sport_summary(student)

    return render(
        request,
        'dojo/coach_student_detail.html',
        {
            'organization': organization,
            'student': student,
            'point_events': point_events,
            'achievements': achievements,
            'rank_info': rank_info,
            'place': place,
            'sport_summary': sport_summary,
            'attendance_summary': get_athlete_attendance_summary(student),
            'can_view_sensitive_athlete_data': True,
        }
    )


@coach_required
def student_edit(request, student_id, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    student = get_coach_student_or_404(
        request.user,
        organization,
        student_id,
        Student.objects.select_related(
            'group',
            'group__organization_sport',
            'group__organization_sport__sport',
            'user',
        ),
    )

    if request.method == 'POST':
        form = StudentUpdateForm(
            request.POST,
            instance=student,
            group=student.group,
        )

        if form.is_valid():
            updated_student = update_student_from_form(student, form)

            return redirect(
                'dojo:coach_student_detail',
                organization_slug=organization.slug,
                student_id=updated_student.id,
            )
    else:
        form = StudentUpdateForm(instance=student, group=student.group)

    return render(
        request,
        'dojo/student_form.html',
        {
            'organization': organization,
            'form': form,
            'group': student.group,
            'student': student,
            'page_title': 'Редактировать ученика',
            'button_text': 'Сохранить изменения',
        }
    )

@coach_required
def student_password_change(request, student_id, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    student = get_coach_student_or_404(
        request.user,
        organization,
        student_id,
        Student.objects.select_related(
            'group',
            'group__organization_sport',
            'group__organization_sport__sport',
            'user',
        ),
    )

    if student.user is None:
        raise Http404

    if request.method == 'POST':
        form = StudentPasswordChangeForm(request.POST)

        if form.is_valid():
            student.user.set_password(form.cleaned_data['password'])
            student.user.save(update_fields=['password'])

            return redirect(
                'dojo:coach_student_detail',
                organization_slug=organization.slug,
                student_id=student.id,
            )
    else:
        form = StudentPasswordChangeForm()

    return render(
        request,
        'dojo/student_password_form.html',
        {
            'organization': organization,
            'form': form,
            'student': student,
        }
    )

@coach_required
def student_delete(request, student_id, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    student = get_coach_student_or_404(
        request.user,
        organization,
        student_id,
        Student.objects.select_related(
            'group',
            'group__organization_sport',
            'group__organization_sport__sport',
            'user',
        ),
    )

    group = student.group
    user = student.user

    if request.method == 'POST':
        archive_student(student, actor=request.user, archive_user=user is not None)

        return redirect(
            'dojo:coach_group_detail',
            organization_slug=organization.slug,
            group_id=group.id,
        )

    return render(
        request,
        'dojo/student_confirm_delete.html',
        {
            'organization': organization,
            'student': student,
            'group': group,
        }
    )


@coach_required
def point_event_create(request, student_id, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    student = get_coach_student_or_404(
        request.user,
        organization,
        student_id,
        Student.objects.select_related(
            'group',
            'group__organization_sport',
            'group__organization_sport__sport',
        ),
    )

    if request.method == 'POST':
        form = PointEventForm(
            request.POST,
            student=student,
            organization=organization,
        )

        if form.is_valid():
            create_point_event(student, request.user, form.cleaned_data)

            return redirect(
                'dojo:coach_student_detail',
                organization_slug=organization.slug,
                student_id=student.id,
            )
    else:
        form = PointEventForm(student=student, organization=organization)

    return render(
        request,
        'dojo/point_event_form.html',
        {
            'organization': organization,
            'form': form,
            'student': student,
            'page_title': 'Начисление очков',
            'button_text': 'Сохранить начисление',
        }
    )


@coach_required
def point_event_edit(request, event_id, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    point_event = get_coach_point_event_or_404(
        request.user,
        organization,
        event_id,
        PointEvent.objects.select_related(
            'student',
            'student__group',
            'student__group__organization_sport',
            'student__group__organization_sport__sport',
        ),
    )

    student = point_event.student

    if request.method == 'POST':
        form = PointEventForm(
            request.POST,
            instance=point_event,
            student=student,
            organization=organization,
        )

        if form.is_valid():
            update_point_event(point_event, form)

            return redirect(
                'dojo:coach_student_detail',
                organization_slug=organization.slug,
                student_id=student.id,
            )
    else:
        form = PointEventForm(
            instance=point_event,
            student=student,
            organization=organization,
        )

    return render(
        request,
        'dojo/point_event_form.html',
        {
            'organization': organization,
            'form': form,
            'student': student,
            'page_title': 'Редактирование начисления',
            'button_text': 'Сохранить изменения',
        }
    )


@coach_required
def point_event_delete(request, event_id, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    point_event = get_coach_point_event_or_404(
        request.user,
        organization,
        event_id,
        PointEvent.objects.select_related(
            'student',
            'student__group',
            'student__group__organization_sport',
            'student__group__organization_sport__sport',
        ),
    )

    student = point_event.student

    if request.method == 'POST':
        delete_point_event(point_event)

        return redirect(
            'dojo:coach_student_detail',
            organization_slug=organization.slug,
            student_id=student.id,
        )

    return render(
        request,
        'dojo/point_event_confirm_delete.html',
        {
            'organization': organization,
            'point_event': point_event,
            'student': student,
        }
    )


@coach_required
def student_achievement_create(request, student_id, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    student = get_coach_student_or_404(
        request.user,
        organization,
        student_id,
        Student.objects.select_related(
            'group',
            'group__organization_sport',
            'group__organization_sport__sport',
        ),
    )

    if request.method == 'POST':
        form = StudentAchievementForm(
            request.POST,
            student=student,
            organization=organization,
        )

        if form.is_valid():
            award_student_achievement(
                student,
                form.cleaned_data['achievement'],
                request.user,
                form.cleaned_data.get('coach_comment', ''),
            )

            return redirect(
                'dojo:coach_student_detail',
                organization_slug=organization.slug,
                student_id=student.id,
            )
    else:
        form = StudentAchievementForm(
            student=student,
            organization=organization,
        )

    return render(
        request,
        'dojo/student_achievement_form.html',
        {
            'organization': organization,
            'form': form,
            'student': student,
        }
    )


@coach_required
def student_achievement_delete(
    request,
    student_achievement_id,
    organization_slug=None,
):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    student_achievement = get_coach_student_achievement_or_404(
        request.user,
        organization,
        student_achievement_id,
        StudentAchievement.objects.select_related(
            'student',
            'student__group',
            'student__group__organization_sport',
            'student__group__organization_sport__sport',
            'achievement',
        ),
    )

    student = student_achievement.student

    if request.method == 'POST':
        student_achievement.delete()

        return redirect(
            'dojo:coach_student_detail',
            organization_slug=organization.slug,
            student_id=student.id,
        )

    return render(
        request,
        'dojo/student_achievement_confirm_delete.html',
        {
            'organization': organization,
            'student_achievement': student_achievement,
            'student': student,
        }
    )


@student_required
def student_my_profile(request, organization_slug=None):
    organization = get_student_organization_or_404(
        request.user,
        organization_slug,
    )
    student = get_object_or_404(
        Student.objects.select_related(
            'group',
            'group__organization_sport',
            'group__organization_sport__sport',
            'user',
        ),
        user=request.user,
        organization=organization,
    )

    point_events = student.point_events.select_related('coach')[:20]

    achievements = student.student_achievements.select_related(
        'achievement',
        'awarded_by',
    )

    rating = get_group_rating(student.group)
    rank_info = get_rank_info(student.total_points)
    place = get_student_place(student)
    sport_summary = get_student_sport_summary(student)

    return render(
        request,
        'dojo/student_my_profile.html',
        {
            'organization': organization,
            'student': student,
            'point_events': point_events,
            'achievements': achievements,
            'rating': rating,
            'rank_info': rank_info,
            'place': place,
            'sport_summary': sport_summary,
            'attendance_summary': get_athlete_attendance_summary(student),
            'student_dashboard': get_student_dashboard_context(student),
        }
    )

@student_required
def student_avatar_update(request, organization_slug=None):
    organization = get_student_organization_or_404(
        request.user,
        organization_slug,
    )
    student = get_object_or_404(
        Student.objects.select_related(
            'group',
            'group__organization_sport',
            'group__organization_sport__sport',
            'user',
        ),
        user=request.user,
        organization=organization,
    )

    if request.method == 'POST':
        form = StudentAvatarForm(request.POST, instance=student)

        if form.is_valid():
            form.save()

            return redirect(
                'dojo:student_my_profile',
                organization_slug=organization.slug,
            )
    else:
        form = StudentAvatarForm(instance=student)

    return render(
        request,
        'dojo/student_avatar_form.html',
        {
            'organization': organization,
            'form': form,
            'student': student,
        }
    )
