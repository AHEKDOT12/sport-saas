from django.contrib.auth import get_user_model

from .models import AuditLog


def get_target_data(target):
    if target is None:
        return '', ''

    return target.__class__.__name__, str(target.pk or '')


def log_audit_event(
    event,
    organization=None,
    actor=None,
    target=None,
    metadata=None,
):
    target_type, target_id = get_target_data(target)

    return AuditLog.objects.create(
        organization=organization,
        actor=actor if getattr(actor, 'is_authenticated', True) else None,
        event=event,
        target_type=target_type,
        target_id=target_id,
        metadata=metadata or {},
    )


def archive_organization(organization, actor=None):
    organization.is_active = False
    organization.save(update_fields=['is_active'])
    log_audit_event(
        AuditLog.EVENT_ORGANIZATION_ARCHIVED,
        organization=organization,
        actor=actor,
        target=organization,
    )

    return organization


def archive_branch(branch, actor=None):
    branch.is_active = False
    branch.save(update_fields=['is_active'])
    log_audit_event(
        AuditLog.EVENT_BRANCH_ARCHIVED,
        organization=branch.organization,
        actor=actor,
        target=branch,
    )

    return branch


def archive_group(group, actor=None):
    group.is_active = False
    group.save(update_fields=['is_active'])
    group.athlete_memberships.filter(is_active=True).update(is_active=False)
    log_audit_event(
        AuditLog.EVENT_GROUP_ARCHIVED,
        organization=group.organization,
        actor=actor,
        target=group,
    )

    return group


def archive_student(student, actor=None, archive_user=False):
    student.status = student.STATUS_ARCHIVED
    student.group_memberships.filter(is_active=True).update(is_active=False)
    student.save(update_fields=['status'])
    log_audit_event(
        AuditLog.EVENT_ATHLETE_ARCHIVED,
        organization=student.organization,
        actor=actor,
        target=student,
    )

    if archive_user and student.user_id:
        archive_user_account(student.user, student.organization, actor)

    return student


def archive_membership(membership, actor=None):
    membership.is_active = False
    membership.save(update_fields=['is_active'])
    log_audit_event(
        AuditLog.EVENT_MEMBERSHIP_ARCHIVED,
        organization=membership.organization,
        actor=actor,
        target=membership,
    )

    return membership


def archive_athlete_group_membership(membership, actor=None):
    membership.is_active = False
    membership.save(update_fields=['is_active'])
    log_audit_event(
        AuditLog.EVENT_MEMBERSHIP_ARCHIVED,
        organization=membership.group.organization,
        actor=actor,
        target=membership,
    )

    return membership


def archive_user_account(user, organization=None, actor=None):
    user.is_active = False
    user.save(update_fields=['is_active'])
    log_audit_event(
        AuditLog.EVENT_USER_ARCHIVED,
        organization=organization,
        actor=actor,
        target=user,
    )

    return user


def archive_user_by_id(user_id, organization=None, actor=None):
    User = get_user_model()
    user = User.objects.get(pk=user_id)

    return archive_user_account(user, organization=organization, actor=actor)
