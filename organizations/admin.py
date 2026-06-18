from django.contrib import admin
from django.contrib.admin.sites import NotRegistered
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

from .audit import (
    archive_branch,
    archive_membership,
    archive_organization,
    archive_user_account,
)
from .models import (
    Branch,
    AuditLog,
    Invitation,
    Organization,
    OrganizationMember,
    OrganizationSport,
    OrganizationSubscription,
    Sport,
    SubscriptionPlan,
)


def archive_selected_organizations(modeladmin, request, queryset):
    for organization in queryset:
        archive_organization(organization, actor=request.user)


archive_selected_organizations.short_description = 'Archive selected organizations'


def archive_selected_branches(modeladmin, request, queryset):
    for branch in queryset.select_related('organization'):
        archive_branch(branch, actor=request.user)


archive_selected_branches.short_description = 'Archive selected branches'


def archive_selected_memberships(modeladmin, request, queryset):
    for membership in queryset.select_related('organization', 'user'):
        archive_membership(membership, actor=request.user)


archive_selected_memberships.short_description = 'Archive selected memberships'


def archive_selected_users(modeladmin, request, queryset):
    for user in queryset:
        archive_user_account(user, actor=request.user)


archive_selected_users.short_description = 'Archive selected users'


class ArchiveInsteadOfDeleteAdminMixin:
    actions = ()

    def has_delete_permission(self, request, obj=None):
        return False


try:
    admin.site.unregister(User)
except NotRegistered:
    pass


@admin.register(User)
class ArchiveUserAdmin(UserAdmin):
    actions = (archive_selected_users,)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = (
        'created_at',
        'organization',
        'actor',
        'event',
        'target_type',
        'target_id',
    )
    list_filter = ('event', 'organization', 'created_at')
    search_fields = (
        'organization__name',
        'actor__username',
        'event',
        'target_type',
        'target_id',
    )
    readonly_fields = (
        'organization',
        'actor',
        'event',
        'target_type',
        'target_id',
        'metadata',
        'created_at',
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class OrganizationMemberInline(admin.TabularInline):
    model = OrganizationMember
    extra = 0
    can_delete = False
    fields = (
        'user',
        'role',
        'is_active',
        'invited_by',
        'joined_at',
    )
    readonly_fields = ('joined_at',)


class OrganizationSportInline(admin.TabularInline):
    model = OrganizationSport
    extra = 0
    can_delete = False
    fields = ('sport', 'name', 'is_active')


class BranchInline(admin.TabularInline):
    model = Branch
    extra = 0
    can_delete = False
    fields = ('name', 'address', 'is_active')


class OrganizationSubscriptionInline(admin.StackedInline):
    model = OrganizationSubscription
    extra = 0
    fields = (
        'plan',
        'status',
        'trial_ends_at',
        'starts_at',
        'ends_at',
    )


@admin.register(Organization)
class OrganizationAdmin(ArchiveInsteadOfDeleteAdminMixin, admin.ModelAdmin):
    actions = (archive_selected_organizations,)
    list_display = (
        'name',
        'slug',
        'owner',
        'subscription_status',
        'is_active',
        'created_at',
    )
    list_filter = (
        'subscription_status',
        'is_active',
        'country',
        'interface_language',
    )
    search_fields = (
        'name',
        'slug',
        'owner__username',
        'contact_email',
    )
    prepopulated_fields = {'slug': ('name',)}
    readonly_fields = ('created_at', 'updated_at')
    inlines = (
        BranchInline,
        OrganizationSportInline,
        OrganizationMemberInline,
        OrganizationSubscriptionInline,
    )


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'code')
    prepopulated_fields = {'code': ('name',)}


@admin.register(OrganizationSubscription)
class OrganizationSubscriptionAdmin(admin.ModelAdmin):
    list_display = (
        'organization',
        'plan',
        'status',
        'trial_ends_at',
        'starts_at',
        'ends_at',
    )
    list_filter = ('plan', 'status')
    search_fields = ('organization__name', 'organization__slug')


@admin.register(Invitation)
class InvitationAdmin(admin.ModelAdmin):
    list_display = (
        'email',
        'organization',
        'role',
        'status',
        'invited_by',
        'expires_at',
        'accepted_at',
    )
    list_filter = ('organization', 'role', 'status', 'expires_at')
    search_fields = (
        'email',
        'organization__name',
        'organization__slug',
        'token',
    )
    readonly_fields = ('token', 'created_at', 'accepted_at')


@admin.register(OrganizationMember)
class OrganizationMemberAdmin(ArchiveInsteadOfDeleteAdminMixin, admin.ModelAdmin):
    actions = (archive_selected_memberships,)
    list_display = (
        'organization',
        'user',
        'role',
        'is_active',
        'invited_by',
        'joined_at',
    )
    list_filter = (
        'role',
        'is_active',
        'organization',
    )
    search_fields = (
        'organization__name',
        'organization__slug',
        'user__username',
        'user__email',
    )
    readonly_fields = ('joined_at',)


@admin.register(Sport)
class SportAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'code')
    prepopulated_fields = {'code': ('name',)}


@admin.register(OrganizationSport)
class OrganizationSportAdmin(admin.ModelAdmin):
    list_display = ('organization', 'sport', 'name', 'is_active')
    list_filter = ('organization', 'sport', 'is_active')
    search_fields = (
        'organization__name',
        'sport__name',
        'sport__code',
        'name',
    )


@admin.register(Branch)
class BranchAdmin(ArchiveInsteadOfDeleteAdminMixin, admin.ModelAdmin):
    actions = (archive_selected_branches,)
    list_display = ('name', 'organization', 'is_active', 'created_at')
    list_filter = ('organization', 'is_active')
    search_fields = ('name', 'address', 'organization__name')
    readonly_fields = ('created_at', 'updated_at')
