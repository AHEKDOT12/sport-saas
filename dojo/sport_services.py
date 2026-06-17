from decimal import Decimal, InvalidOperation

from django import forms

from organizations.models import Sport

from .models import Student


SPORT_FIELD_DEFINITIONS = {
    Sport.CODE_JUDO: (
        {
            'name': 'belt',
            'label': 'Пояс',
            'field_class': forms.ChoiceField,
            'kwargs': {
                'choices': Student.BELT_CHOICES,
            },
        },
    ),
    Sport.CODE_SWIMMING: (
        {
            'name': 'swimming_style',
            'label': 'Стиль',
            'field_class': forms.CharField,
            'kwargs': {'max_length': 50},
        },
        {
            'name': 'swimming_distance',
            'label': 'Дистанция, м',
            'field_class': forms.IntegerField,
            'kwargs': {'min_value': 1},
        },
        {
            'name': 'swimming_time',
            'label': 'Время',
            'field_class': forms.CharField,
            'kwargs': {'max_length': 50},
        },
    ),
    Sport.CODE_GYMNASTICS: (
        {
            'name': 'gymnastics_element',
            'label': 'Элемент',
            'field_class': forms.CharField,
            'kwargs': {'max_length': 100},
        },
        {
            'name': 'gymnastics_difficulty',
            'label': 'Сложность',
            'field_class': forms.CharField,
            'kwargs': {'max_length': 50},
        },
        {
            'name': 'gymnastics_score',
            'label': 'Оценка',
            'field_class': forms.DecimalField,
            'kwargs': {
                'min_value': Decimal('0'),
                'max_digits': 5,
                'decimal_places': 2,
            },
        },
    ),
    Sport.CODE_FOOTBALL: (
        {
            'name': 'football_position',
            'label': 'Позиция',
            'field_class': forms.CharField,
            'kwargs': {'max_length': 50},
        },
        {
            'name': 'football_goals',
            'label': 'Голы',
            'field_class': forms.IntegerField,
            'kwargs': {'min_value': 0},
        },
        {
            'name': 'football_assists',
            'label': 'Передачи',
            'field_class': forms.IntegerField,
            'kwargs': {'min_value': 0},
        },
        {
            'name': 'football_minutes',
            'label': 'Минуты',
            'field_class': forms.IntegerField,
            'kwargs': {'min_value': 0},
        },
    ),
}


SPORT_DATA_KEYS = {
    Sport.CODE_JUDO: ('belt',),
    Sport.CODE_SWIMMING: ('style', 'distance', 'time'),
    Sport.CODE_GYMNASTICS: ('element', 'difficulty', 'score'),
    Sport.CODE_FOOTBALL: ('position', 'goals', 'assists', 'minutes'),
}


def get_group_sport_code(group):
    return group.organization_sport.sport.code


def get_sport_field_definitions(group):
    return SPORT_FIELD_DEFINITIONS.get(get_group_sport_code(group), ())


def add_sport_fields(form, group, student=None):
    for definition in get_sport_field_definitions(group):
        field = definition['field_class'](
            label=definition['label'],
            required=True,
            **definition.get('kwargs', {}),
        )

        if isinstance(field, forms.ChoiceField):
            field.widget = forms.Select(attrs={'class': 'form-input'})
        elif isinstance(field, forms.IntegerField):
            field.widget = forms.NumberInput(attrs={'class': 'form-input'})
        elif isinstance(field, forms.DecimalField):
            field.widget = forms.NumberInput(
                attrs={'class': 'form-input', 'step': '0.01'}
            )
        else:
            field.widget.attrs.update({'class': 'form-input'})

        form.fields[definition['name']] = field

    if student is not None:
        set_initial_sport_values(form, group, student)


def set_initial_sport_values(form, group, student):
    sport_code = get_group_sport_code(group)
    sport_data = student.sport_data or {}

    if sport_code == Sport.CODE_JUDO:
        form.fields['belt'].initial = (
            student.sport_level
            or sport_data.get('sport_level')
            or student.belt
        )
    elif sport_code == Sport.CODE_SWIMMING:
        form.fields['swimming_style'].initial = sport_data.get('style', '')
        form.fields['swimming_distance'].initial = sport_data.get('distance')
        form.fields['swimming_time'].initial = sport_data.get('time', '')
    elif sport_code == Sport.CODE_GYMNASTICS:
        form.fields['gymnastics_element'].initial = sport_data.get('element', '')
        form.fields['gymnastics_difficulty'].initial = sport_data.get(
            'difficulty',
            '',
        )
        form.fields['gymnastics_score'].initial = sport_data.get('score')
    elif sport_code == Sport.CODE_FOOTBALL:
        form.fields['football_position'].initial = sport_data.get('position', '')
        form.fields['football_goals'].initial = sport_data.get('goals')
        form.fields['football_assists'].initial = sport_data.get('assists')
        form.fields['football_minutes'].initial = sport_data.get('minutes')


def build_student_sport_data(group, cleaned_data):
    sport_code = get_group_sport_code(group)

    if sport_code == Sport.CODE_JUDO:
        return {'sport_level': cleaned_data['belt']}

    if sport_code == Sport.CODE_SWIMMING:
        return {
            'style': cleaned_data['swimming_style'],
            'distance': cleaned_data['swimming_distance'],
            'time': cleaned_data['swimming_time'],
        }

    if sport_code == Sport.CODE_GYMNASTICS:
        return {
            'element': cleaned_data['gymnastics_element'],
            'difficulty': cleaned_data['gymnastics_difficulty'],
            'score': decimal_to_string(cleaned_data['gymnastics_score']),
        }

    if sport_code == Sport.CODE_FOOTBALL:
        return {
            'position': cleaned_data['football_position'],
            'goals': cleaned_data['football_goals'],
            'assists': cleaned_data['football_assists'],
            'minutes': cleaned_data['football_minutes'],
        }

    return {}


def get_student_belt(group, cleaned_data):
    if get_group_sport_code(group) == Sport.CODE_JUDO:
        return cleaned_data['belt']

    return Student.BELT_WHITE


def get_student_sport_level(group, cleaned_data):
    if get_group_sport_code(group) == Sport.CODE_JUDO:
        return cleaned_data['belt']

    return ''


def update_student_sport_data(student, cleaned_data):
    student.belt = get_student_belt(student.group, cleaned_data)
    student.sport_level = get_student_sport_level(student.group, cleaned_data)
    student.sport_data = build_student_sport_data(student.group, cleaned_data)
    student.save(update_fields=['belt', 'sport_level', 'sport_data'])

    return student


def decimal_to_string(value):
    if value in (None, ''):
        return ''

    try:
        return str(Decimal(value).normalize())
    except (InvalidOperation, TypeError):
        return str(value)


def get_student_sport_summary(student):
    sport_code = get_group_sport_code(student.group)
    sport_data = student.sport_data or {}

    if sport_code == Sport.CODE_JUDO:
        return [
            ('Спортивный уровень', get_judo_level_display(student.sport_level)),
        ]

    if sport_code == Sport.CODE_SWIMMING:
        return [
            ('Стиль', sport_data.get('style', '')),
            ('Дистанция', format_value(sport_data.get('distance'), 'м')),
            ('Время', sport_data.get('time', '')),
        ]

    if sport_code == Sport.CODE_GYMNASTICS:
        return [
            ('Элемент', sport_data.get('element', '')),
            ('Сложность', sport_data.get('difficulty', '')),
            ('Оценка', sport_data.get('score', '')),
        ]

    if sport_code == Sport.CODE_FOOTBALL:
        return [
            ('Позиция', sport_data.get('position', '')),
            ('Голы', sport_data.get('goals', 0)),
            ('Передачи', sport_data.get('assists', 0)),
            ('Минуты', sport_data.get('minutes', 0)),
        ]

    return []


def get_judo_level_display(level):
    choices = dict(Student.BELT_CHOICES)

    return choices.get(level, level)


def format_value(value, suffix):
    if value in (None, ''):
        return ''

    return f'{value} {suffix}'
