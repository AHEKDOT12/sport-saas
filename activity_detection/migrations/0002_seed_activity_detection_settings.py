from django.db import migrations


def forwards(apps, schema_editor):
    Organization = apps.get_model('organizations', 'Organization')
    ActivityDetectionSettings = apps.get_model(
        'activity_detection',
        'ActivityDetectionSettings',
    )

    for organization in Organization.objects.all():
        ActivityDetectionSettings.objects.get_or_create(
            organization=organization,
        )


def backwards(apps, schema_editor):
    ActivityDetectionSettings = apps.get_model(
        'activity_detection',
        'ActivityDetectionSettings',
    )
    ActivityDetectionSettings.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ('activity_detection', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
