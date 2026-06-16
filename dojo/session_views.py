from django.db import transaction
from django.shortcuts import redirect, render

from .decorators import coach_required
from .forms import AttendanceBulkForm, TrainingSessionForm
from .models import Group, TrainingSession
from .services import (
    cancel_training_session,
    create_training_session,
    get_coach_group_or_404,
    get_coach_organization_or_404,
    get_coach_training_session_or_404,
    get_group_attendance_summary,
    get_session_attendance_athletes,
    get_session_attendance_summary,
    save_session_attendance,
    update_training_session,
)


@coach_required
def training_session_list(request, group_id, organization_slug=None):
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
        ),
    )
    sessions = TrainingSession.objects.filter(
        organization=organization,
        group=group,
    ).select_related('coach')

    return render(
        request,
        'dojo/training_session_list.html',
        {
            'organization': organization,
            'group': group,
            'sessions': sessions,
            'attendance_summary': get_group_attendance_summary(group),
        }
    )


@coach_required
def training_session_create(request, group_id, organization_slug=None):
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
        form = TrainingSessionForm(
            request.POST,
            organization=organization,
            coach=request.user,
        )

        if form.is_valid():
            with transaction.atomic():
                session = create_training_session(
                    organization,
                    request.user,
                    form.cleaned_data,
                )

            return redirect(
                'dojo:training_session_detail',
                organization_slug=organization.slug,
                session_id=session.id,
            )
    else:
        form = TrainingSessionForm(
            initial={
                'group': group,
                'duration_minutes': 60,
            },
            organization=organization,
            coach=request.user,
        )

    return render(
        request,
        'dojo/training_session_form.html',
        {
            'organization': organization,
            'group': group,
            'form': form,
            'page_title': 'Создать занятие',
            'button_text': 'Создать занятие',
        }
    )


@coach_required
def training_session_detail(request, session_id, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    session = get_coach_training_session_or_404(
        request.user,
        organization,
        session_id,
        TrainingSession.objects.select_related(
            'group',
            'group__branch',
            'group__organization_sport',
            'coach',
        ),
    )
    athletes = get_session_attendance_athletes(session)

    return render(
        request,
        'dojo/training_session_detail.html',
        {
            'organization': organization,
            'session': session,
            'group': session.group,
            'athletes': athletes,
            'attendance_summary': get_session_attendance_summary(session),
        }
    )


@coach_required
def training_session_edit(request, session_id, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    session = get_coach_training_session_or_404(
        request.user,
        organization,
        session_id,
        TrainingSession.objects.select_related('group'),
    )

    if request.method == 'POST':
        form = TrainingSessionForm(
            request.POST,
            instance=session,
            organization=organization,
            coach=request.user,
        )

        if form.is_valid():
            with transaction.atomic():
                session = update_training_session(
                    session,
                    request.user,
                    form.cleaned_data,
                )

            return redirect(
                'dojo:training_session_detail',
                organization_slug=organization.slug,
                session_id=session.id,
            )
    else:
        form = TrainingSessionForm(
            instance=session,
            organization=organization,
            coach=request.user,
        )

    return render(
        request,
        'dojo/training_session_form.html',
        {
            'organization': organization,
            'group': session.group,
            'session': session,
            'form': form,
            'page_title': 'Редактировать занятие',
            'button_text': 'Сохранить изменения',
        }
    )


@coach_required
def training_session_cancel(request, session_id, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    session = get_coach_training_session_or_404(
        request.user,
        organization,
        session_id,
        TrainingSession.objects.select_related('group'),
    )

    if request.method == 'POST':
        cancel_training_session(session)

        return redirect(
            'dojo:training_session_detail',
            organization_slug=organization.slug,
            session_id=session.id,
        )

    return render(
        request,
        'dojo/training_session_cancel.html',
        {
            'organization': organization,
            'session': session,
            'group': session.group,
        }
    )


@coach_required
def training_session_attendance(request, session_id, organization_slug=None):
    organization = get_coach_organization_or_404(
        request.user,
        organization_slug,
    )
    session = get_coach_training_session_or_404(
        request.user,
        organization,
        session_id,
        TrainingSession.objects.select_related(
            'group',
            'group__branch',
            'group__organization_sport',
        ),
    )
    athletes = get_session_attendance_athletes(session)

    if request.method == 'POST':
        form = AttendanceBulkForm(
            request.POST,
            session=session,
            athletes=athletes,
        )

        if form.is_valid():
            save_session_attendance(
                session,
                request.user,
                form.get_attendance_updates(),
            )

            return redirect(
                'dojo:training_session_detail',
                organization_slug=organization.slug,
                session_id=session.id,
            )
    else:
        form = AttendanceBulkForm(session=session, athletes=athletes)

    return render(
        request,
        'dojo/training_session_attendance.html',
        {
            'organization': organization,
            'session': session,
            'group': session.group,
            'form': form,
            'attendance_rows': form.rows,
        }
    )
