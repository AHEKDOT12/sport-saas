from django.shortcuts import get_object_or_404

from .models import Organization, OrganizationMember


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
