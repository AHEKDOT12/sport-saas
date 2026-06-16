from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import AccessMixin

from .services import (
    get_active_organization_membership,
    get_organization_by_slug,
)


class OrganizationRequiredMixin:
    organization_slug_url_kwarg = 'organization_slug'
    organization_context_object_name = 'organization'

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)
        self.organization = self.get_organization()

    def get_organization(self):
        return get_organization_by_slug(
            self.kwargs[self.organization_slug_url_kwarg]
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context[self.organization_context_object_name] = self.organization
        return context


class OrganizationMemberRequiredMixin(OrganizationRequiredMixin, AccessMixin):
    login_url = 'accounts:login'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()

        self.organization_member = get_active_organization_membership(
            request.user,
            self.organization,
        )

        if self.organization_member is None:
            raise PermissionDenied

        if not self.check_organization_member_permissions():
            raise PermissionDenied

        return super().dispatch(request, *args, **kwargs)

    def check_organization_member_permissions(self):
        return True

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['organization_member'] = self.organization_member
        return context


class OrganizationRoleRequiredMixin(OrganizationMemberRequiredMixin):
    allowed_organization_roles = ()

    def get_allowed_organization_roles(self):
        return self.allowed_organization_roles

    def check_organization_member_permissions(self):
        allowed_roles = self.get_allowed_organization_roles()

        if not allowed_roles:
            return True

        return self.organization_member.has_role(allowed_roles)
