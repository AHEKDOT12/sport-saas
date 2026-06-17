from django.urls import path

from .views import (
    InvitationCreateView,
    OrganizationDashboardView,
    SubscriptionDetailView,
    SubscriptionSwitchPlanView,
)


app_name = 'organizations'

urlpatterns = [
    path('', OrganizationDashboardView.as_view(), name='dashboard'),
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
