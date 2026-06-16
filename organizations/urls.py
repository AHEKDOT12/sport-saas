from django.urls import path

from .views import OrganizationDashboardView


app_name = 'organizations'

urlpatterns = [
    path('', OrganizationDashboardView.as_view(), name='dashboard'),
]
