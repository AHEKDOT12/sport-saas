from django.db.utils import OperationalError, ProgrammingError
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from .audit import log_audit_event
from .models import AuditLog, Organization, OrganizationMember


def safe_log_audit_event(*args, **kwargs):
    try:
        return log_audit_event(*args, **kwargs)
    except (OperationalError, ProgrammingError):
        return None


@receiver(post_save, sender=Organization)
def audit_organization_created(sender, instance, created, **kwargs):
    if not created:
        return

    safe_log_audit_event(
        AuditLog.EVENT_ORGANIZATION_CREATED,
        organization=instance,
        actor=instance.owner,
        target=instance,
    )


@receiver(pre_save, sender=OrganizationMember)
def store_previous_member_role(sender, instance, **kwargs):
    if not instance.pk:
        instance._audit_previous_role = None
        return

    previous = (
        OrganizationMember.objects
        .filter(pk=instance.pk)
        .values_list('role', flat=True)
        .first()
    )
    instance._audit_previous_role = previous


@receiver(post_save, sender=OrganizationMember)
def audit_member_role_changed(sender, instance, created, **kwargs):
    if created:
        return

    previous_role = getattr(instance, '_audit_previous_role', None)

    if previous_role == instance.role:
        return

    safe_log_audit_event(
        AuditLog.EVENT_ROLE_CHANGED,
        organization=instance.organization,
        actor=instance.invited_by,
        target=instance,
        metadata={
            'previous_role': previous_role,
            'new_role': instance.role,
            'user_id': instance.user_id,
        },
    )
