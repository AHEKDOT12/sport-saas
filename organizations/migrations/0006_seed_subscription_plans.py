from django.db import migrations


PLAN_DEFINITIONS = {
    'free': {
        'name': 'Free',
        'limits': {
            'sports': 1,
            'coaches': 1,
            'athletes': 30,
            'branches': 1,
        },
        'features': {
            'multiple_groups': False,
            'smart_alerts': False,
            'data_export': False,
            'admins': False,
            'full_audit': False,
        },
    },
    'coach': {
        'name': 'Coach',
        'limits': {
            'sports': 1,
            'coaches': 3,
            'athletes': 150,
            'branches': 1,
        },
        'features': {
            'multiple_groups': True,
            'smart_alerts': True,
            'data_export': True,
            'admins': False,
            'full_audit': False,
        },
    },
    'club': {
        'name': 'Club',
        'limits': {
            'sports': None,
            'coaches': None,
            'athletes': None,
            'branches': None,
        },
        'features': {
            'multiple_groups': True,
            'smart_alerts': True,
            'data_export': True,
            'admins': True,
            'full_audit': True,
        },
    },
}


def forwards(apps, schema_editor):
    Organization = apps.get_model('organizations', 'Organization')
    OrganizationSubscription = apps.get_model(
        'organizations',
        'OrganizationSubscription',
    )
    SubscriptionPlan = apps.get_model('organizations', 'SubscriptionPlan')

    plans = {}

    for code, definition in PLAN_DEFINITIONS.items():
        plan, created = SubscriptionPlan.objects.update_or_create(
            code=code,
            defaults={
                'name': definition['name'],
                'limits': definition['limits'],
                'features': definition['features'],
                'is_active': True,
            },
        )
        plans[code] = plan

    free_plan = plans['free']

    for organization in Organization.objects.all():
        OrganizationSubscription.objects.get_or_create(
            organization=organization,
            defaults={
                'plan': free_plan,
                'status': 'trial',
                'trial_ends_at': organization.trial_ends_at,
            },
        )


def backwards(apps, schema_editor):
    OrganizationSubscription = apps.get_model(
        'organizations',
        'OrganizationSubscription',
    )
    SubscriptionPlan = apps.get_model('organizations', 'SubscriptionPlan')

    OrganizationSubscription.objects.filter(plan__code__in=PLAN_DEFINITIONS).delete()
    SubscriptionPlan.objects.filter(code__in=PLAN_DEFINITIONS).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('organizations', '0005_subscriptionplan_organizationsubscription_invitation'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
