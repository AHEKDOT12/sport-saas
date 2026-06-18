from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.crypto import get_random_string

from .security import validate_image_upload


def generate_invitation_token():
    return get_random_string(48)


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
        validators=[validate_image_upload],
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


class AuditLog(models.Model):
    EVENT_ORGANIZATION_CREATED = 'organization_created'
    EVENT_ROLE_CHANGED = 'role_changed'
    EVENT_INVITATION_SENT = 'invitation_sent'
    EVENT_ATHLETE_ARCHIVED = 'athlete_archived'
    EVENT_ATTENDANCE_CHANGED = 'attendance_changed'
    EVENT_POINTS_AWARDED = 'points_awarded'
    EVENT_POINTS_CANCELLED = 'points_cancelled'
    EVENT_ACHIEVEMENT_AWARDED = 'achievement_awarded'
    EVENT_ALERT_CLOSED = 'alert_closed'
    EVENT_SUBSCRIPTION_CHANGED = 'subscription_changed'
    EVENT_ORGANIZATION_ARCHIVED = 'organization_archived'
    EVENT_BRANCH_ARCHIVED = 'branch_archived'
    EVENT_GROUP_ARCHIVED = 'group_archived'
    EVENT_MEMBERSHIP_ARCHIVED = 'membership_archived'
    EVENT_USER_ARCHIVED = 'user_archived'

    EVENT_CHOICES = [
        (EVENT_ORGANIZATION_CREATED, 'Organization created'),
        (EVENT_ROLE_CHANGED, 'Role changed'),
        (EVENT_INVITATION_SENT, 'Invitation sent'),
        (EVENT_ATHLETE_ARCHIVED, 'Athlete archived'),
        (EVENT_ATTENDANCE_CHANGED, 'Attendance changed'),
        (EVENT_POINTS_AWARDED, 'Points awarded'),
        (EVENT_POINTS_CANCELLED, 'Points cancelled'),
        (EVENT_ACHIEVEMENT_AWARDED, 'Achievement awarded'),
        (EVENT_ALERT_CLOSED, 'Alert closed'),
        (EVENT_SUBSCRIPTION_CHANGED, 'Subscription changed'),
        (EVENT_ORGANIZATION_ARCHIVED, 'Organization archived'),
        (EVENT_BRANCH_ARCHIVED, 'Branch archived'),
        (EVENT_GROUP_ARCHIVED, 'Group archived'),
        (EVENT_MEMBERSHIP_ARCHIVED, 'Membership archived'),
        (EVENT_USER_ARCHIVED, 'User archived'),
    ]

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='audit_logs',
        verbose_name='Organization',
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs',
        verbose_name='Actor',
    )
    event = models.CharField(
        max_length=50,
        choices=EVENT_CHOICES,
        verbose_name='Event',
    )
    target_type = models.CharField(max_length=100, blank=True)
    target_id = models.CharField(max_length=100, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['organization', 'event']),
            models.Index(fields=['actor', 'created_at']),
            models.Index(fields=['target_type', 'target_id']),
        ]
        verbose_name = 'Audit log'
        verbose_name_plural = 'Audit logs'

    def __str__(self):
        return f'{self.event} @ {self.created_at:%Y-%m-%d %H:%M:%S}'


class SubscriptionPlan(models.Model):
    CODE_FREE = 'free'
    CODE_COACH = 'coach'
    CODE_CLUB = 'club'

    code = models.SlugField(
        max_length=50,
        unique=True,
        verbose_name='Code',
    )
    name = models.CharField(max_length=100, verbose_name='Name')
    limits = models.JSONField(default=dict, blank=True, verbose_name='Limits')
    features = models.JSONField(default=dict, blank=True, verbose_name='Features')
    is_active = models.BooleanField(default=True, verbose_name='Is active')

    class Meta:
        ordering = ['name']
        verbose_name = 'Subscription plan'
        verbose_name_plural = 'Subscription plans'

    def __str__(self):
        return self.name


class OrganizationSubscription(models.Model):
    STATUS_TRIAL = 'trial'
    STATUS_ACTIVE = 'active'
    STATUS_PAST_DUE = 'past_due'
    STATUS_CANCELED = 'canceled'
    STATUS_EXPIRED = 'expired'

    STATUS_CHOICES = [
        (STATUS_TRIAL, 'Trial'),
        (STATUS_ACTIVE, 'Active'),
        (STATUS_PAST_DUE, 'Past due'),
        (STATUS_CANCELED, 'Canceled'),
        (STATUS_EXPIRED, 'Expired'),
    ]

    organization = models.OneToOneField(
        Organization,
        on_delete=models.CASCADE,
        related_name='subscription',
        verbose_name='Organization',
    )
    plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.PROTECT,
        related_name='subscriptions',
        verbose_name='Plan',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_TRIAL,
        verbose_name='Status',
    )
    trial_ends_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Trial ends at',
    )
    starts_at = models.DateTimeField(default=timezone.now, verbose_name='Starts at')
    ends_at = models.DateTimeField(null=True, blank=True, verbose_name='Ends at')

    class Meta:
        ordering = ['organization__name']
        verbose_name = 'Organization subscription'
        verbose_name_plural = 'Organization subscriptions'

    def __str__(self):
        return f'{self.organization}: {self.plan}'


class Invitation(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_ACCEPTED = 'accepted'
    STATUS_EXPIRED = 'expired'
    STATUS_CANCELED = 'canceled'

    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_ACCEPTED, 'Accepted'),
        (STATUS_EXPIRED, 'Expired'),
        (STATUS_CANCELED, 'Canceled'),
    ]

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name='invitations',
        verbose_name='Organization',
    )
    email = models.EmailField(verbose_name='Email')
    role = models.CharField(
        max_length=30,
        choices=OrganizationMember.ROLE_CHOICES,
        verbose_name='Role',
    )
    token = models.CharField(
        max_length=64,
        unique=True,
        default=generate_invitation_token,
        verbose_name='Token',
    )
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_organization_invitations',
        verbose_name='Invited by',
    )
    expires_at = models.DateTimeField(verbose_name='Expires at')
    accepted_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Accepted at',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        verbose_name='Status',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Created at')

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['organization', 'status']),
            models.Index(fields=['email', 'status']),
            models.Index(fields=['token']),
        ]
        verbose_name = 'Invitation'
        verbose_name_plural = 'Invitations'

    def __str__(self):
        return f'{self.email} -> {self.organization} ({self.role})'

    @property
    def is_expired(self):
        return self.expires_at <= timezone.now()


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
