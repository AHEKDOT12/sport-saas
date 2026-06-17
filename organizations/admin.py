from django.contrib import admin

from .models import (
    Branch,
    Invitation,
    Organization,
    OrganizationMember,
    OrganizationSport,
    OrganizationSubscription,
    Sport,
    SubscriptionPlan,
)


class OrganizationMemberInline(admin.TabularInline):
    model = OrganizationMember
    extra = 0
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
    fields = ('sport', 'name', 'is_active')


class BranchInline(admin.TabularInline):
    model = Branch
    extra = 0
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
class OrganizationAdmin(admin.ModelAdmin):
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
class OrganizationMemberAdmin(admin.ModelAdmin):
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
class BranchAdmin(admin.ModelAdmin):
    list_display = ('name', 'organization', 'is_active', 'created_at')
    list_filter = ('organization', 'is_active')
    search_fields = ('name', 'address', 'organization__name')
    readonly_fields = ('created_at', 'updated_at')
