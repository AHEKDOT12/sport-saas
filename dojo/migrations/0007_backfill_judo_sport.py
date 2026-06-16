from django.db import migrations


def backfill_judo_sport(apps, schema_editor):
    Group = apps.get_model('dojo', 'Group')
    Student = apps.get_model('dojo', 'Student')
    Sport = apps.get_model('organizations', 'Sport')
    OrganizationSport = apps.get_model('organizations', 'OrganizationSport')

    judo = Sport.objects.get(code='judo')

    for group in Group.objects.select_related('organization').all():
        organization_sport, created = OrganizationSport.objects.get_or_create(
            organization=group.organization,
            sport=judo,
            defaults={
                'name': 'Дзюдо',
                'is_active': True,
            },
        )

        if not organization_sport.is_active:
            organization_sport.is_active = True
            organization_sport.save(update_fields=['is_active'])

        group.organization_sport = organization_sport
        group.save(update_fields=['organization_sport'])

    for student in Student.objects.select_related('group').all():
        student.sport_data = {'belt': student.belt}
        student.save(update_fields=['sport_data'])


class Migration(migrations.Migration):

    dependencies = [
        ('dojo', '0006_group_organization_sport_student_sport_data'),
        ('organizations', '0003_seed_initial_sports'),
    ]

    operations = [
        migrations.RunPython(
            backfill_judo_sport,
            migrations.RunPython.noop,
        ),
    ]
