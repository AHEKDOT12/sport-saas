from rest_framework.permissions import BasePermission, SAFE_METHODS

from .tenant import WRITE_ROLES, user_has_organization_role


class OrganizationWritePermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if request.method in SAFE_METHODS:
            return True

        organization = view.get_organization()

        return user_has_organization_role(
            request.user,
            organization,
            getattr(view, 'write_roles', WRITE_ROLES),
        )
