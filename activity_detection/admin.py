from django.contrib import admin

from .models import ActivityAlert, ActivityDetectionSettings


@admin.register(ActivityDetectionSettings)
class ActivityDetectionSettingsAdmin(admin.ModelAdmin):
    list_display = (
        'organization',
        'attendance_decline_percent',
        'consecutive_absences_threshold',
        'points_decline_percent',
        'inactivity_days_threshold',
        'achievement_inactivity_days_threshold',
    )
    search_fields = ('organization__name', 'organization__slug')


@admin.register(ActivityAlert)
class ActivityAlertAdmin(admin.ModelAdmin):
    list_display = (
        'athlete',
        'organization',
        'group',
        'sport',
        'risk_level',
        'status',
        'created_at',
    )
    list_filter = (
        'organization',
        'sport',
        'risk_level',
        'status',
        'model_version',
    )
    search_fields = (
        'athlete__first_name',
        'athlete__last_name',
        'organization__name',
        'title',
        'explanation',
    )
    readonly_fields = (
        'metrics_snapshot',
        'model_version',
        'created_at',
    )
