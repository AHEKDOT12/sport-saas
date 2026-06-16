from django.db import migrations


DEFAULT_ORGANIZATION_SLUG = 'judo-skill'


def get_default_owner(User, Profile):
    coach_profile = (
        Profile.objects
        .filter(role='coach')
        .select_related('user')
        .order_by('id')
        .first()
    )

    if coach_profile is not None:
        return coach_profile.user

    superuser = User.objects.filter(is_superuser=True).order_by('id').first()

    if superuser is not None:
        return superuser

    return User.objects.order_by('id').first()


def create_unique_default_organization(Organization, owner):
    organization = Organization.objects.filter(
        slug=DEFAULT_ORGANIZATION_SLUG,
    ).first()

    if organization is not None:
        return organization

    return Organization.objects.create(
        name='Judo Skill',
        slug=DEFAULT_ORGANIZATION_SLUG,
        owner=owner,
        contact_email=getattr(owner, 'email', '') or '',
        interface_language='ru',
        subscription_status='trial',
        is_active=True,
    )


def ensure_membership(OrganizationMember, organization, user, role, invited_by=None):
    if user is None:
        return

    OrganizationMember.objects.update_or_create(
        organization=organization,
        user=user,
        defaults={
            'role': role,
            'is_active': True,
            'invited_by': invited_by,
        },
    )


def backfill_default_organization(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    Profile = apps.get_model('dojo', 'Profile')
    Group = apps.get_model('dojo', 'Group')
    Student = apps.get_model('dojo', 'Student')
    PointEvent = apps.get_model('dojo', 'PointEvent')
    Achievement = apps.get_model('dojo', 'Achievement')
    StudentAchievement = apps.get_model('dojo', 'StudentAchievement')
    Organization = apps.get_model('organizations', 'Organization')
    OrganizationMember = apps.get_model('organizations', 'OrganizationMember')

    owner = get_default_owner(User, Profile)

    if owner is None:
        return

    organization = create_unique_default_organization(Organization, owner)

    ensure_membership(
        OrganizationMember,
        organization,
        owner,
        'owner',
    )

    for profile in Profile.objects.select_related('user').all():
        profile.organization = organization
        profile.save(update_fields=['organization'])

        if profile.user_id == owner.id:
            role = 'owner'
        elif profile.role == 'student':
            role = 'athlete'
        else:
            role = 'coach'

        ensure_membership(
            OrganizationMember,
            organization,
            profile.user,
            role,
            invited_by=owner,
        )

    for group in Group.objects.select_related('coach').all():
        group.organization = organization
        group.save(update_fields=['organization'])

        ensure_membership(
            OrganizationMember,
            organization,
            group.coach,
            'coach' if group.coach_id != owner.id else 'owner',
            invited_by=owner,
        )

    for student in Student.objects.select_related('group', 'user').all():
        student.organization = student.group.organization or organization
        student.save(update_fields=['organization'])

        if hasattr(student.user, 'profile'):
            profile = student.user.profile
            profile.organization = student.organization
            profile.save(update_fields=['organization'])

        ensure_membership(
            OrganizationMember,
            student.organization,
            student.user,
            'athlete',
            invited_by=student.group.coach,
        )

    for point_event in PointEvent.objects.select_related('student', 'coach').all():
        point_event.organization = (
            point_event.student.organization or organization
        )
        point_event.save(update_fields=['organization'])

        ensure_membership(
            OrganizationMember,
            point_event.organization,
            point_event.coach,
            'coach' if point_event.coach_id != owner.id else 'owner',
            invited_by=owner,
        )

    Achievement.objects.filter(organization__isnull=True).update(
        organization=organization,
    )

    for student_achievement in StudentAchievement.objects.select_related(
        'student',
        'achievement',
        'awarded_by',
    ):
        student_achievement.organization = (
            student_achievement.student.organization
            or student_achievement.achievement.organization
            or organization
        )
        student_achievement.save(update_fields=['organization'])

        ensure_membership(
            OrganizationMember,
            student_achievement.organization,
            student_achievement.awarded_by,
            'coach',
            invited_by=owner,
        )


class Migration(migrations.Migration):

    dependencies = [
        ('dojo', '0003_achievement_organization_group_organization_and_more'),
    ]

    operations = [
        migrations.RunPython(
            backfill_default_organization,
            migrations.RunPython.noop,
        ),
    ]
