from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    ActivityAlertViewSet,
    AnalyticsView,
    AthleteViewSet,
    AttendanceViewSet,
    GroupViewSet,
    OpenApiSchemaView,
    OrganizationViewSet,
    PointEventViewSet,
    TrainingSessionViewSet,
    AchievementViewSet,
)


app_name = 'api'

router = DefaultRouter()
router.register('organizations', OrganizationViewSet, basename='organization')
router.register('groups', GroupViewSet, basename='group')
router.register('athletes', AthleteViewSet, basename='athlete')
router.register('sessions', TrainingSessionViewSet, basename='session')
router.register('attendance', AttendanceViewSet, basename='attendance')
router.register('point-events', PointEventViewSet, basename='point-event')
router.register('achievements', AchievementViewSet, basename='achievement')
router.register('activity-alerts', ActivityAlertViewSet, basename='activity-alert')

urlpatterns = [
    path('', include(router.urls)),
    path('analytics/', AnalyticsView.as_view(), name='analytics'),
    path('schema/', OpenApiSchemaView.as_view(), name='openapi-schema'),
]
