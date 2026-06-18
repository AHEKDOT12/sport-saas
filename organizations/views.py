from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect
from django.views.generic import TemplateView, View

from .forms import InvitationForm, SubscriptionPlanSwitchForm
from .mixins import OrganizationMemberRequiredMixin, OrganizationRoleRequiredMixin
from .models import OrganizationMember
from .dashboard_services import (
    get_attention_page_context,
    get_organization_dashboard_context,
    get_parent_dashboard_context,
)
from .services import (
    accept_invitation,
    create_invitation,
    get_limit_usage,
    get_or_create_subscription,
    get_pending_invitation_by_token,
    switch_subscription_plan,
)


class OrganizationDashboardView(OrganizationMemberRequiredMixin, TemplateView):
    template_name = 'organizations/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(get_organization_dashboard_context(self.organization))

        return context


class AttentionRequiredView(OrganizationRoleRequiredMixin, TemplateView):
    template_name = 'organizations/attention_required.html'
    allowed_organization_roles = (
        OrganizationMember.ROLE_OWNER,
        OrganizationMember.ROLE_ADMIN,
        OrganizationMember.ROLE_COACH,
        OrganizationMember.ROLE_ASSISTANT_COACH,
    )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        filters = {
            'branch': self.request.GET.get('branch', ''),
            'sport': self.request.GET.get('sport', ''),
            'group': self.request.GET.get('group', ''),
            'trainer': self.request.GET.get('trainer', ''),
            'risk': self.request.GET.get('risk', ''),
            'status': self.request.GET.get('status', ''),
            'period': self.request.GET.get('period', '30'),
        }
        context.update(get_attention_page_context(self.organization, filters))

        return context


class ParentDashboardView(OrganizationRoleRequiredMixin, TemplateView):
    template_name = 'organizations/parent_dashboard.html'
    allowed_organization_roles = (
        OrganizationMember.ROLE_PARENT,
    )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            get_parent_dashboard_context(self.organization, self.request.user)
        )

        return context


class SubscriptionDetailView(OrganizationRoleRequiredMixin, TemplateView):
    template_name = 'organizations/subscription_detail.html'
    allowed_organization_roles = (
        OrganizationMember.ROLE_OWNER,
        OrganizationMember.ROLE_ADMIN,
    )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['subscription'] = get_or_create_subscription(self.organization)
        context['limit_usage'] = get_limit_usage(self.organization)
        context['plan_form'] = SubscriptionPlanSwitchForm()
        context['invitation_form'] = InvitationForm()
        context['pending_invitations'] = (
            self.organization.invitations
            .filter(status='pending')
            .select_related('invited_by')
        )

        return context


class SubscriptionSwitchPlanView(OrganizationRoleRequiredMixin, View):
    allowed_organization_roles = (
        OrganizationMember.ROLE_OWNER,
        OrganizationMember.ROLE_ADMIN,
    )

    def post(self, request, *args, **kwargs):
        form = SubscriptionPlanSwitchForm(request.POST)

        if form.is_valid():
            switch_subscription_plan(
                self.organization,
                form.cleaned_data['plan'],
                actor=request.user,
            )
            messages.success(request, 'Тариф переключён в демо-режиме.')

        return redirect(
            'organizations:subscription_detail',
            organization_slug=self.organization.slug,
        )


class InvitationCreateView(OrganizationRoleRequiredMixin, View):
    allowed_organization_roles = (
        OrganizationMember.ROLE_OWNER,
        OrganizationMember.ROLE_ADMIN,
    )

    def post(self, request, *args, **kwargs):
        form = InvitationForm(request.POST)

        if form.is_valid():
            try:
                create_invitation(
                    organization=self.organization,
                    email=form.cleaned_data['email'],
                    role=form.cleaned_data['role'],
                    invited_by=request.user,
                    request=request,
                )
                messages.success(request, 'Приглашение отправлено.')
            except ValidationError as exc:
                messages.error(request, '; '.join(exc.messages))

        return redirect(
            'organizations:subscription_detail',
            organization_slug=self.organization.slug,
        )


class InvitationAcceptView(LoginRequiredMixin, View):
    login_url = 'accounts:login'

    def get(self, request, token):
        invitation = get_pending_invitation_by_token(token)

        return self.accept(request, invitation)

    def post(self, request, token):
        invitation = get_pending_invitation_by_token(token)

        return self.accept(request, invitation)

    def accept(self, request, invitation):
        try:
            accept_invitation(invitation, request.user)
        except PermissionDenied:
            raise

        messages.success(request, 'Приглашение принято.')

        return redirect(
            'organizations:dashboard',
            organization_slug=invitation.organization.slug,
        )
