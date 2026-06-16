from django.db import migrations


INITIAL_SPORTS = [
    ('judo', 'Дзюдо'),
    ('swimming', 'Плавание'),
    ('gymnastics', 'Спортивная гимнастика'),
    ('football', 'Футбол'),
]


def seed_initial_sports(apps, schema_editor):
    Sport = apps.get_model('organizations', 'Sport')
    Organization = apps.get_model('organizations', 'Organization')
    OrganizationSport = apps.get_model('organizations', 'OrganizationSport')

    sports = {}

    for code, name in INITIAL_SPORTS:
        sport, created = Sport.objects.get_or_create(
            code=code,
            defaults={
                'name': name,
                'is_active': True,
            },
        )

        if not created and sport.name != name:
            sport.name = name
            sport.is_active = True
            sport.save(update_fields=['name', 'is_active'])

        sports[code] = sport

    for organization in Organization.objects.all():
        for code, name in INITIAL_SPORTS:
            OrganizationSport.objects.get_or_create(
                organization=organization,
                sport=sports[code],
                defaults={
                    'name': name,
                    'is_active': True,
                },
            )


class Migration(migrations.Migration):

    dependencies = [
        ('organizations', '0002_sport_organizationsport'),
    ]

    operations = [
        migrations.RunPython(
            seed_initial_sports,
            migrations.RunPython.noop,
        ),
    ]
