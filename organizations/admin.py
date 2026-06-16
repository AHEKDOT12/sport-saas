from django.contrib import admin

from .models import Organization, OrganizationMember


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
    inlines = (OrganizationMemberInline,)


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
