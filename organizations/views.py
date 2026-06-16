from django.views.generic import TemplateView

from .mixins import OrganizationMemberRequiredMixin


class OrganizationDashboardView(OrganizationMemberRequiredMixin, TemplateView):
    template_name = 'organizations/dashboard.html'
