from django.shortcuts import get_object_or_404
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from dojo.models import Student

from .audit import log_audit_event
from .models import (
    AuditLog,
    Invitation,
    Organization,
    OrganizationMember,
    OrganizationSport,
    OrganizationSubscription,
    SubscriptionPlan,
)


PLAN_DEFINITIONS = {
    SubscriptionPlan.CODE_FREE: {
        'name': 'Free',
        'limits': {
            'sports': 1,
            'coaches': 1,
            'athletes': 30,
            'branches': 1,
        },
        'features': {
            'multiple_groups': False,
            'smart_alerts': False,
            'data_export': False,
            'admins': False,
            'full_audit': False,
        },
    },
    SubscriptionPlan.CODE_COACH: {
        'name': 'Coach',
        'limits': {
            'sports': 1,
            'coaches': 3,
            'athletes': 150,
            'branches': 1,
        },
        'features': {
            'multiple_groups': True,
            'smart_alerts': True,
            'data_export': True,
            'admins': False,
            'full_audit': False,
        },
    },
    SubscriptionPlan.CODE_CLUB: {
        'name': 'Club',
        'limits': {
            'sports': None,
            'coaches': None,
            'athletes': None,
            'branches': None,
        },
        'features': {
            'multiple_groups': True,
            'smart_alerts': True,
            'data_export': True,
            'admins': True,
            'full_audit': True,
        },
    },
}

COACH_ROLES = (
    OrganizationMember.ROLE_OWNER,
    OrganizationMember.ROLE_ADMIN,
    OrganizationMember.ROLE_COACH,
    OrganizationMember.ROLE_ASSISTANT_COACH,
)

ADMIN_ROLES = (
    OrganizationMember.ROLE_OWNER,
    OrganizationMember.ROLE_ADMIN,
)


def get_organization_by_slug(organization_slug):
    return get_object_or_404(
        Organization,
        slug=organization_slug,
        is_active=True,
    )


def get_active_organization_membership(user, organization):
    if not user.is_authenticated:
        return None

    return (
        OrganizationMember.objects
        .filter(
            organization=organization,
            user=user,
            is_active=True,
        )
        .select_related('organization', 'user')
        .first()
    )


def seed_subscription_plans():
    plans = {}

    for code, definition in PLAN_DEFINITIONS.items():
        plan, created = SubscriptionPlan.objects.update_or_create(
            code=code,
            defaults={
                'name': definition['name'],
                'limits': definition['limits'],
                'features': definition['features'],
                'is_active': True,
            },
        )
        plans[code] = plan

    return plans


def get_free_plan():
    plans = seed_subscription_plans()

    return plans[SubscriptionPlan.CODE_FREE]


def get_or_create_subscription(organization):
    subscription, created = OrganizationSubscription.objects.get_or_create(
        organization=organization,
        defaults={
            'plan': get_free_plan(),
            'status': OrganizationSubscription.STATUS_TRIAL,
            'trial_ends_at': organization.trial_ends_at,
        },
    )

    return subscription


def switch_subscription_plan(organization, plan, actor=None):
    previous_plan = None
    subscription = get_or_create_subscription(organization)
    previous_plan = subscription.plan
    subscription.plan = plan
    subscription.status = OrganizationSubscription.STATUS_ACTIVE
    subscription.starts_at = timezone.now()
    subscription.ends_at = None
    subscription.save(
        update_fields=[
            'plan',
            'status',
            'starts_at',
            'ends_at',
        ]
    )
    organization.subscription_status = Organization.SUBSCRIPTION_ACTIVE
    organization.save(update_fields=['subscription_status'])
    log_audit_event(
        AuditLog.EVENT_SUBSCRIPTION_CHANGED,
        organization=organization,
        actor=actor,
        target=subscription,
        metadata={
            'previous_plan': previous_plan.code if previous_plan else None,
            'new_plan': plan.code,
        },
    )

    return subscription


def get_subscription_limit(organization, limit_name):
    subscription = get_or_create_subscription(organization)

    return subscription.plan.limits.get(limit_name)


def count_organization_sports(organization):
    return OrganizationSport.objects.filter(
        organization=organization,
        is_active=True,
    ).count()


def count_organization_coaches(organization):
    return OrganizationMember.objects.filter(
        organization=organization,
        is_active=True,
        role__in=COACH_ROLES,
    ).count()


def count_organization_athletes(organization):
    return Student.objects.filter(
        organization=organization,
        status=Student.STATUS_ACTIVE,
    ).count()


def count_pending_coach_invitations(organization):
    return Invitation.objects.filter(
        organization=organization,
        status=Invitation.STATUS_PENDING,
        role__in=COACH_ROLES,
        expires_at__gt=timezone.now(),
    ).count()


def get_limit_usage(organization):
    subscription = get_or_create_subscription(organization)

    return {
        'plan': subscription.plan,
        'sports': {
            'used': count_organization_sports(organization),
            'limit': subscription.plan.limits.get('sports'),
        },
        'coaches': {
            'used': count_organization_coaches(organization),
            'limit': subscription.plan.limits.get('coaches'),
        },
        'athletes': {
            'used': count_organization_athletes(organization),
            'limit': subscription.plan.limits.get('athletes'),
        },
    }


def ensure_limit_available(organization, limit_name, increment=1):
    limit = get_subscription_limit(organization, limit_name)

    if limit is None:
        return True

    usage_getters = {
        'sports': count_organization_sports,
        'coaches': count_organization_coaches,
        'athletes': count_organization_athletes,
    }
    used = usage_getters[limit_name](organization)

    if used + increment > limit:
        raise ValidationError(
            f'Лимит тарифа превышен: {limit_name} {used + increment}/{limit}.'
        )

    return True


def ensure_coach_invitation_limit_available(organization):
    limit = get_subscription_limit(organization, 'coaches')

    if limit is None:
        return True

    used = (
        count_organization_coaches(organization)
        + count_pending_coach_invitations(organization)
    )

    if used + 1 > limit:
        raise ValidationError('Лимит тренеров на текущем тарифе превышен.')

    return True


def create_invitation(
    organization,
    email,
    role,
    invited_by,
    request=None,
    expires_in_days=7,
):
    if role in COACH_ROLES:
        ensure_coach_invitation_limit_available(organization)

    invitation = Invitation.objects.create(
        organization=organization,
        email=email.lower(),
        role=role,
        invited_by=invited_by,
        expires_at=timezone.now() + timezone.timedelta(days=expires_in_days),
    )

    accept_path = reverse(
        'organization_invitation_accept',
        kwargs={'token': invitation.token},
    )
    accept_url = request.build_absolute_uri(accept_path) if request else accept_path
    send_mail(
        subject=f'Приглашение в {organization.name}',
        message=(
            f'Вас пригласили в {organization.name} с ролью '
            f'{invitation.get_role_display()}.\n\n'
            f'Принять приглашение: {accept_url}'
        ),
        from_email='noreply@judoskill.local',
        recipient_list=[invitation.email],
        fail_silently=False,
    )
    log_audit_event(
        AuditLog.EVENT_INVITATION_SENT,
        organization=organization,
        actor=invited_by,
        target=invitation,
        metadata={
            'email': invitation.email,
            'role': invitation.role,
            'expires_at': invitation.expires_at.isoformat(),
        },
    )

    return invitation


def get_pending_invitation_by_token(token):
    invitation = get_object_or_404(
        Invitation.objects.select_related('organization', 'invited_by'),
        token=token,
    )

    if invitation.status != Invitation.STATUS_PENDING:
        raise PermissionDenied

    if invitation.is_expired:
        invitation.status = Invitation.STATUS_EXPIRED
        invitation.save(update_fields=['status'])
        raise PermissionDenied

    return invitation


def accept_invitation(invitation, user):
    if invitation.is_expired:
        invitation.status = Invitation.STATUS_EXPIRED
        invitation.save(update_fields=['status'])
        raise PermissionDenied

    if invitation.status != Invitation.STATUS_PENDING:
        raise PermissionDenied

    if user.email and user.email.lower() != invitation.email.lower():
        raise PermissionDenied

    with transaction.atomic():
        OrganizationMember.objects.update_or_create(
            organization=invitation.organization,
            user=user,
            defaults={
                'role': invitation.role,
                'is_active': True,
                'invited_by': invitation.invited_by,
            },
        )
        invitation.status = Invitation.STATUS_ACCEPTED
        invitation.accepted_at = timezone.now()
        invitation.save(update_fields=['status', 'accepted_at'])

    return invitation
