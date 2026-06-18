from django.contrib import admin

from organizations.audit import (
    archive_athlete_group_membership,
    archive_group,
    archive_student,
)

from .models import (
    Achievement,
    Attendance,
    AthleteGroupMembership,
    Group,
    PointEvent,
    PointRule,
    Profile,
    Student,
    StudentAchievement,
    TrainingSession,
)
from .services import recalculate_student_points


def archive_selected_groups(modeladmin, request, queryset):
    for group in queryset.select_related('organization'):
        archive_group(group, actor=request.user)


archive_selected_groups.short_description = 'Archive selected groups'


def archive_selected_students(modeladmin, request, queryset):
    for student in queryset.select_related('organization', 'user'):
        archive_student(
            student,
            actor=request.user,
            archive_user=student.user_id is not None,
        )


archive_selected_students.short_description = 'Archive selected athletes'


def archive_selected_athlete_group_memberships(modeladmin, request, queryset):
    for membership in queryset.select_related('group', 'group__organization'):
        archive_athlete_group_membership(membership, actor=request.user)


archive_selected_athlete_group_memberships.short_description = 'Archive selected memberships'


class ArchiveInsteadOfDeleteAdminMixin:
    actions = ()

    def has_delete_permission(self, request, obj=None):
        return False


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
class GroupAdmin(ArchiveInsteadOfDeleteAdminMixin, admin.ModelAdmin):
    actions = (archive_selected_groups,)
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
class StudentAdmin(ArchiveInsteadOfDeleteAdminMixin, admin.ModelAdmin):
    actions = (archive_selected_students,)
    list_display = (
        'last_name',
        'first_name',
        'organization',
        'group',
        'age',
        'status',
        'total_points',
        'sport_level',
        'created_at',
    )
    list_filter = ('organization', 'group', 'status', 'gender', 'sport_level')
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
class AthleteGroupMembershipAdmin(
    ArchiveInsteadOfDeleteAdminMixin,
    admin.ModelAdmin,
):
    actions = (archive_selected_athlete_group_memberships,)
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


@admin.register(PointRule)
class PointRuleAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'organization',
        'organization_sport',
        'sport',
        'points',
        'category',
        'importance',
        'is_active',
        'is_default',
    )
    list_filter = (
        'organization',
        'organization_sport',
        'sport',
        'category',
        'importance',
        'is_active',
        'is_default',
    )
    search_fields = ('name', 'description', 'organization__name')


@admin.register(PointEvent)
class PointEventAdmin(admin.ModelAdmin):
    list_display = (
        'athlete',
        'group',
        'organization',
        'created_by',
        'point_rule',
        'points',
        'category',
        'importance',
        'comment',
        'created_at',
    )
    list_filter = (
        'organization',
        'group',
        'point_rule',
        'category',
        'importance',
        'created_by',
        'created_at',
    )
    search_fields = (
        'athlete__first_name',
        'athlete__last_name',
        'organization__name',
        'comment',
    )

    def save_model(self, request, obj, form, change):
        athlete = obj.athlete or obj.student

        if athlete is not None:
            obj.student = athlete
            obj.athlete = athlete
            obj.organization = athlete.organization

            if obj.group_id is None:
                obj.group = athlete.group

        if obj.created_by_id is None:
            obj.created_by = obj.coach

        if obj.coach_id is None:
            obj.coach = obj.created_by

        super().save_model(request, obj, form, change)

        if athlete is not None:
            recalculate_student_points(athlete)

    def delete_model(self, request, obj):
        student = obj.athlete or obj.student
        super().delete_model(request, obj)
        recalculate_student_points(student)

    def delete_queryset(self, request, queryset):
        students = list({event.athlete or event.student for event in queryset})
        super().delete_queryset(request, queryset)

        for student in students:
            recalculate_student_points(student)


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'organization',
        'organization_sport',
        'sport',
        'importance',
        'icon',
    )
    list_filter = ('organization', 'organization_sport', 'sport', 'importance')
    search_fields = ('title', 'organization__name', 'description')


@admin.register(StudentAchievement)
class StudentAchievementAdmin(admin.ModelAdmin):
    list_display = (
        'student',
        'organization',
        'achievement',
        'importance',
        'awarded_by',
        'awarded_at',
    )
    list_filter = ('organization', 'achievement', 'importance', 'awarded_at')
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
