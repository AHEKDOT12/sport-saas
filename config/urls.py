from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('org/<slug:organization_slug>/', include('organizations.urls')),
    path('org/<slug:organization_slug>/', include('dojo.urls')),
    path('', include('accounts.urls')),
    path('', include('dojo.legacy_urls')),
]
