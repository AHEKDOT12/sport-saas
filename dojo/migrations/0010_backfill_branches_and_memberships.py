from django.db import migrations


def backfill_branches_and_memberships(apps, schema_editor):
    Branch = apps.get_model('organizations', 'Branch')
    Group = apps.get_model('dojo', 'Group')
    Student = apps.get_model('dojo', 'Student')
    AthleteGroupMembership = apps.get_model('dojo', 'AthleteGroupMembership')

    for group in Group.objects.select_related('organization').all():
        branch, created = Branch.objects.get_or_create(
            organization=group.organization,
            name='Основной филиал',
            defaults={
                'address': '',
                'is_active': True,
            },
        )

        group.branch = branch
        group.is_active = True
        group.save(update_fields=['branch', 'is_active'])

    for student in Student.objects.select_related('group').all():
        student.joined_at = student.created_at
        student.status = 'active'
        student.save(update_fields=['joined_at', 'status'])

        AthleteGroupMembership.objects.get_or_create(
            athlete=student,
            group=student.group,
            defaults={
                'joined_at': student.created_at,
                'is_active': True,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ('dojo', '0009_group_additional_trainers_group_age_category_and_more'),
        ('organizations', '0004_branch'),
    ]

    operations = [
        migrations.RunPython(
            backfill_branches_and_memberships,
            migrations.RunPython.noop,
        ),
    ]
