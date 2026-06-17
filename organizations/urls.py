from django.urls import path

from .views import (
    AttentionRequiredView,
    InvitationCreateView,
    OrganizationDashboardView,
    ParentDashboardView,
    SubscriptionDetailView,
    SubscriptionSwitchPlanView,
)


app_name = 'organizations'

urlpatterns = [
    path('', OrganizationDashboardView.as_view(), name='dashboard'),
    path(
        'attention/',
        AttentionRequiredView.as_view(),
        name='attention_required',
    ),
    path('parent/', ParentDashboardView.as_view(), name='parent_dashboard'),
    path(
        'subscription/',
        SubscriptionDetailView.as_view(),
        name='subscription_detail',
    ),
    path(
        'subscription/switch/',
        SubscriptionSwitchPlanView.as_view(),
        name='subscription_switch',
    ),
    path(
        'invitations/create/',
        InvitationCreateView.as_view(),
        name='invitation_create',
    ),
]
