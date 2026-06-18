from django.http import Http404

from organizations.models import Organization, OrganizationMember


WRITE_ROLES = (
    OrganizationMember.ROLE_OWNER,
    OrganizationMember.ROLE_ADMIN,
    OrganizationMember.ROLE_COACH,
    OrganizationMember.ROLE_ASSISTANT_COACH,
)

ADMIN_ROLES = (
    OrganizationMember.ROLE_OWNER,
    OrganizationMember.ROLE_ADMIN,
)


def get_user_organization_memberships(user):
    return (
        OrganizationMember.objects
        .filter(
            user=user,
            is_active=True,
            organization__is_active=True,
        )
        .select_related('organization')
    )


def get_user_organizations(user):
    return (
        Organization.objects
        .filter(
            members__user=user,
            members__is_active=True,
            is_active=True,
        )
        .distinct()
    )


def get_request_organization_slug(request):
    return (
        request.query_params.get('organization')
        or request.query_params.get('organization_slug')
        or request.headers.get('X-Organization-Slug')
    )


def resolve_request_organization(request):
    memberships = get_user_organization_memberships(request.user)
    slug = get_request_organization_slug(request)

    if slug:
        membership = memberships.filter(organization__slug=slug).first()

        if membership is None:
            raise Http404

        request.organization_membership = membership
        return membership.organization

    membership_count = memberships.count()

    if membership_count != 1:
        raise Http404

    membership = memberships.first()
    request.organization_membership = membership

    return membership.organization


def user_has_organization_role(user, organization, roles):
    return OrganizationMember.objects.filter(
        user=user,
        organization=organization,
        is_active=True,
        role__in=roles,
    ).exists()
