from django.conf import settings
from django.db import models


class Organization(models.Model):
    SUBSCRIPTION_TRIAL = 'trial'
    SUBSCRIPTION_ACTIVE = 'active'
    SUBSCRIPTION_PAST_DUE = 'past_due'
    SUBSCRIPTION_CANCELED = 'canceled'
    SUBSCRIPTION_SUSPENDED = 'suspended'

    SUBSCRIPTION_STATUS_CHOICES = [
        (SUBSCRIPTION_TRIAL, 'Trial'),
        (SUBSCRIPTION_ACTIVE, 'Active'),
        (SUBSCRIPTION_PAST_DUE, 'Past due'),
        (SUBSCRIPTION_CANCELED, 'Canceled'),
        (SUBSCRIPTION_SUSPENDED, 'Suspended'),
    ]

    name = models.CharField(max_length=150, verbose_name='Name')
    slug = models.SlugField(
        max_length=80,
        unique=True,
        verbose_name='Slug',
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='owned_organizations',
        verbose_name='Owner',
    )
    contact_email = models.EmailField(blank=True, verbose_name='Contact email')
    phone = models.CharField(max_length=40, blank=True, verbose_name='Phone')
    timezone = models.CharField(
        max_length=64,
        default='UTC',
        verbose_name='Timezone',
    )
    country = models.CharField(max_length=64, blank=True, verbose_name='Country')
    interface_language = models.CharField(
        max_length=10,
        default='ru',
        verbose_name='Interface language',
    )
    logo = models.FileField(
        upload_to='organization_logos/',
        blank=True,
        verbose_name='Logo',
    )
    branding_settings = models.JSONField(
        default=dict,
        blank=True,
        verbose_name='Branding settings',
    )
    subscription_status = models.CharField(
        max_length=20,
        choices=SUBSCRIPTION_STATUS_CHOICES,
        default=SUBSCRIPTION_TRIAL,
        verbose_name='Subscription status',
    )
    trial_ends_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Trial ends at',
    )
    is_active = models.BooleanField(default=True, verbose_name='Is active')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Created at')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Updated at')

    class Meta:
        ordering = ['name']
        verbose_name = 'Organization'
        verbose_name_plural = 'Organizations'

    def __str__(self):
        return self.name


class OrganizationMember(models.Model):
    ROLE_OWNER = 'owner'
    ROLE_ADMIN = 'admin'
    ROLE_COACH = 'coach'
    ROLE_ASSISTANT_COACH = 'assistant_coach'
    ROLE_ATHLETE = 'athlete'
    ROLE_PARENT = 'parent'
    ROLE_VIEWER = 'viewer'

    ROLE_CHOICES = [
        (ROLE_OWNER, 'Owner'),
        (ROLE_ADMIN, 'Admin'),
        (ROLE_COACH, 'Coach'),
        (ROLE_ASSISTANT_COACH, 'Assistant coach'),
        (ROLE_ATHLETE, 'Athlete'),
        (ROLE_PARENT, 'Parent'),
        (ROLE_VIEWER, 'Viewer'),
    ]

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name='members',
        verbose_name='Organization',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='organization_memberships',
        verbose_name='User',
    )
    role = models.CharField(
        max_length=30,
        choices=ROLE_CHOICES,
        verbose_name='Role',
    )
    is_active = models.BooleanField(default=True, verbose_name='Is active')
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sent_organization_invitations',
        verbose_name='Invited by',
    )
    joined_at = models.DateTimeField(auto_now_add=True, verbose_name='Joined at')

    class Meta:
        ordering = ['organization__name', 'user__username']
        constraints = [
            models.UniqueConstraint(
                fields=['organization', 'user'],
                name='unique_organization_member_user',
            ),
        ]
        indexes = [
            models.Index(fields=['organization', 'role']),
            models.Index(fields=['user', 'is_active']),
        ]
        verbose_name = 'Organization member'
        verbose_name_plural = 'Organization members'

    def __str__(self):
        return f'{self.user} in {self.organization} ({self.role})'

    def has_role(self, roles):
        if isinstance(roles, str):
            roles = [roles]

        return self.role in roles


class Sport(models.Model):
    CODE_JUDO = 'judo'
    CODE_SWIMMING = 'swimming'
    CODE_GYMNASTICS = 'gymnastics'
    CODE_FOOTBALL = 'football'

    code = models.SlugField(
        max_length=50,
        unique=True,
        verbose_name='Code',
    )
    name = models.CharField(max_length=100, verbose_name='Name')
    is_active = models.BooleanField(default=True, verbose_name='Is active')

    class Meta:
        ordering = ['name']
        verbose_name = 'Sport'
        verbose_name_plural = 'Sports'

    def __str__(self):
        return self.name


class OrganizationSport(models.Model):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name='organization_sports',
        verbose_name='Organization',
    )
    sport = models.ForeignKey(
        Sport,
        on_delete=models.PROTECT,
        related_name='organization_sports',
        verbose_name='Sport',
    )
    name = models.CharField(max_length=100, verbose_name='Name')
    is_active = models.BooleanField(default=True, verbose_name='Is active')

    class Meta:
        ordering = ['organization__name', 'name']
        constraints = [
            models.UniqueConstraint(
                fields=['organization', 'sport'],
                name='unique_organization_sport',
            ),
        ]
        indexes = [
            models.Index(fields=['organization', 'is_active']),
            models.Index(fields=['sport', 'is_active']),
        ]
        verbose_name = 'Organization sport'
        verbose_name_plural = 'Organization sports'

    def __str__(self):
        return f'{self.organization}: {self.name}'


class Branch(models.Model):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name='branches',
        verbose_name='Organization',
    )
    name = models.CharField(max_length=150, verbose_name='Name')
    address = models.TextField(blank=True, verbose_name='Address')
    is_active = models.BooleanField(default=True, verbose_name='Is active')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Created at')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Updated at')

    class Meta:
        ordering = ['organization__name', 'name']
        indexes = [
            models.Index(fields=['organization', 'is_active']),
        ]
        verbose_name = 'Branch'
        verbose_name_plural = 'Branches'

    def __str__(self):
        return f'{self.organization}: {self.name}'
