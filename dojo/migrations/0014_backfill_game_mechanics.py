from django.db import migrations


DEFAULT_RULES = (
    {
        'name': 'Посещение тренировки',
        'description': 'Базовое начисление за присутствие на занятии.',
        'points': 10,
        'category': 'attendance',
        'importance': 'small',
        'is_default': True,
    },
    {
        'name': 'Технический прогресс',
        'description': 'Освоение или заметное улучшение технического навыка.',
        'points': 30,
        'category': 'technique',
        'importance': 'medium',
        'is_default': True,
    },
    {
        'name': 'Соревновательный результат',
        'description': 'Значимый результат на соревновании или контрольном старте.',
        'points': 100,
        'category': 'competition',
        'importance': 'major',
        'is_default': True,
    },
    {
        'name': 'Ручная корректировка',
        'description': 'Совместимое правило для ранее созданных начислений.',
        'points': 0,
        'category': 'other',
        'importance': 'medium',
        'is_default': False,
    },
)


def get_primary_organization_sport(organization_sports, organization_id):
    org_sports = organization_sports.filter(organization_id=organization_id)
    judo_org_sport = org_sports.filter(sport__code='judo').first()

    return judo_org_sport or org_sports.order_by('id').first()


def create_default_rules(apps, schema_editor):
    PointRule = apps.get_model('dojo', 'PointRule')
    OrganizationSport = apps.get_model('organizations', 'OrganizationSport')

    for organization_sport in OrganizationSport.objects.select_related(
        'organization',
        'sport',
    ):
        for rule in DEFAULT_RULES:
            PointRule.objects.get_or_create(
                organization=organization_sport.organization,
                organization_sport=organization_sport,
                name=rule['name'],
                defaults={
                    'sport': organization_sport.sport,
                    'description': rule['description'],
                    'points': rule['points'],
                    'category': rule['category'],
                    'importance': rule['importance'],
                    'is_active': True,
                    'is_default': rule['is_default'],
                },
            )


def backfill_students(apps, schema_editor):
    Student = apps.get_model('dojo', 'Student')

    for student in Student.objects.select_related(
        'group',
        'group__organization_sport',
        'group__organization_sport__sport',
    ):
        sport_code = student.group.organization_sport.sport.code
        sport_data = dict(student.sport_data or {})

        if sport_code == 'judo':
            sport_level = student.belt
            sport_data.pop('belt', None)
            sport_data['sport_level'] = sport_level
        else:
            sport_level = ''
            sport_data.pop('belt', None)
            sport_data.pop('sport_level', None)

        student.sport_level = sport_level
        student.sport_data = sport_data
        student.save(update_fields=['sport_level', 'sport_data'])


def backfill_point_events(apps, schema_editor):
    PointEvent = apps.get_model('dojo', 'PointEvent')
    PointRule = apps.get_model('dojo', 'PointRule')

    for event in PointEvent.objects.select_related(
        'student',
        'student__group',
        'student__group__organization_sport',
        'coach',
    ):
        athlete = event.student
        group = athlete.group
        point_rule = PointRule.objects.filter(
            organization=event.organization,
            organization_sport=group.organization_sport,
            name='Ручная корректировка',
        ).first()

        event.athlete = athlete
        event.group = group
        event.created_by = event.coach
        event.point_rule = point_rule
        event.category = 'other'
        event.importance = 'medium'
        event.save(
            update_fields=[
                'athlete',
                'group',
                'created_by',
                'point_rule',
                'category',
                'importance',
            ]
        )


def backfill_achievements(apps, schema_editor):
    Achievement = apps.get_model('dojo', 'Achievement')
    StudentAchievement = apps.get_model('dojo', 'StudentAchievement')
    OrganizationSport = apps.get_model('organizations', 'OrganizationSport')

    organization_sports = OrganizationSport.objects.select_related('sport')

    for achievement in Achievement.objects.all():
        if achievement.organization_id:
            organization_sport = get_primary_organization_sport(
                organization_sports,
                achievement.organization_id,
            )

            if organization_sport is not None:
                achievement.organization_sport = organization_sport
                achievement.sport = organization_sport.sport

        achievement.importance = 'medium'
        achievement.save(
            update_fields=[
                'organization_sport',
                'sport',
                'importance',
            ]
        )

    for student_achievement in StudentAchievement.objects.select_related(
        'achievement',
    ):
        student_achievement.importance = student_achievement.achievement.importance
        student_achievement.coach_comment = ''
        student_achievement.save(
            update_fields=[
                'importance',
                'coach_comment',
            ]
        )


def forwards(apps, schema_editor):
    create_default_rules(apps, schema_editor)
    backfill_students(apps, schema_editor)
    backfill_point_events(apps, schema_editor)
    backfill_achievements(apps, schema_editor)


def backwards(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('dojo', '0013_achievement_importance_and_more'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
