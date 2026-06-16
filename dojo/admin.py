from django.contrib import admin

from .models import (
    Achievement,
    Attendance,
    AthleteGroupMembership,
    Group,
    PointEvent,
    Profile,
    Student,
    StudentAchievement,
    TrainingSession,
)
from .services import recalculate_student_points


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'organization')
    list_filter = ('role', 'organization')
    search_fields = (
        'user__username',
        'user__first_name',
        'user__last_name',
        'organization__name',
    )


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'organization',
        'branch',
        'organization_sport',
        'coach',
        'is_active',
        'created_at',
    )
    list_filter = (
        'organization',
        'branch',
        'organization_sport',
        'coach',
        'is_active',
    )
    search_fields = (
        'name',
        'organization__name',
        'organization_sport__name',
        'coach__username',
    )
    filter_horizontal = ('additional_trainers',)


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = (
        'last_name',
        'first_name',
        'organization',
        'group',
        'age',
        'status',
        'total_points',
        'belt',
        'created_at',
    )
    list_filter = ('organization', 'group', 'status', 'gender', 'belt')
    search_fields = (
        'first_name',
        'last_name',
        'organization__name',
        'group__organization_sport__name',
        'user__username',
    )

    def save_model(self, request, obj, form, change):
        if obj.group_id:
            obj.organization = obj.group.organization

        super().save_model(request, obj, form, change)


@admin.register(AthleteGroupMembership)
class AthleteGroupMembershipAdmin(admin.ModelAdmin):
    list_display = (
        'athlete',
        'group',
        'joined_at',
        'left_at',
        'is_active',
    )
    list_filter = (
        'group__organization',
        'group',
        'is_active',
    )
    search_fields = (
        'athlete__first_name',
        'athlete__last_name',
        'group__name',
    )


@admin.register(TrainingSession)
class TrainingSessionAdmin(admin.ModelAdmin):
    list_display = (
        'scheduled_at',
        'organization',
        'group',
        'coach',
        'duration_minutes',
        'status',
    )
    list_filter = ('organization', 'group', 'coach', 'status', 'scheduled_at')
    search_fields = (
        'group__name',
        'coach__username',
        'topic',
        'notes',
    )

    def save_model(self, request, obj, form, change):
        if obj.group_id:
            obj.organization = obj.group.organization

        super().save_model(request, obj, form, change)


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = (
        'session',
        'athlete',
        'status',
        'marked_by',
        'marked_at',
    )
    list_filter = (
        'session__organization',
        'session__group',
        'status',
        'marked_at',
    )
    search_fields = (
        'athlete__first_name',
        'athlete__last_name',
        'session__group__name',
        'comment',
    )


@admin.register(PointEvent)
class PointEventAdmin(admin.ModelAdmin):
    list_display = (
        'student',
        'organization',
        'coach',
        'points',
        'comment',
        'created_at',
    )
    list_filter = ('organization', 'coach', 'created_at')
    search_fields = (
        'student__first_name',
        'student__last_name',
        'organization__name',
        'comment',
    )

    def save_model(self, request, obj, form, change):
        if obj.student_id:
            obj.organization = obj.student.organization

        super().save_model(request, obj, form, change)
        recalculate_student_points(obj.student)

    def delete_model(self, request, obj):
        student = obj.student
        super().delete_model(request, obj)
        recalculate_student_points(student)

    def delete_queryset(self, request, queryset):
        students = list({event.student for event in queryset})
        super().delete_queryset(request, queryset)

        for student in students:
            recalculate_student_points(student)


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ('title', 'organization', 'description', 'icon')
    list_filter = ('organization',)
    search_fields = ('title', 'organization__name')


@admin.register(StudentAchievement)
class StudentAchievementAdmin(admin.ModelAdmin):
    list_display = (
        'student',
        'organization',
        'achievement',
        'awarded_by',
        'awarded_at',
    )
    list_filter = ('organization', 'achievement', 'awarded_at')
    search_fields = (
        'student__first_name',
        'student__last_name',
        'organization__name',
        'achievement__title',
    )

    def save_model(self, request, obj, form, change):
        if obj.student_id:
            obj.organization = obj.student.organization

        super().save_model(request, obj, form, change)
