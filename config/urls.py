from django.contrib import admin
from django.urls import include, path

from organizations.views import InvitationAcceptView

urlpatterns = [
    path('admin/', admin.site.urls),
    path(
        'invitations/<str:token>/',
        InvitationAcceptView.as_view(),
        name='organization_invitation_accept',
    ),
    path('api/v1/', include('api.urls')),
    path('org/<slug:organization_slug>/', include('organizations.urls')),
    path('org/<slug:organization_slug>/', include('dojo.urls')),
    path('', include('accounts.urls')),
    path('', include('dojo.legacy_urls')),
]
