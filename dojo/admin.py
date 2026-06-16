from django.contrib import admin

from .models import (
    Achievement,
    Group,
    PointEvent,
    Profile,
    Student,
    StudentAchievement,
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
    list_display = ('name', 'organization', 'coach', 'created_at')
    list_filter = ('organization', 'coach')
    search_fields = ('name', 'organization__name', 'coach__username')


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = (
        'last_name',
        'first_name',
        'organization',
        'age',
        'group',
        'total_points',
        'belt',
        'created_at',
    )
    list_filter = ('organization', 'group', 'belt')
    search_fields = (
        'first_name',
        'last_name',
        'organization__name',
        'user__username',
    )

    def save_model(self, request, obj, form, change):
        if obj.group_id:
            obj.organization = obj.group.organization

        super().save_model(request, obj, form, change)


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
