from django import forms
from django.contrib.auth.models import User
from django.db.models import Q

from organizations.models import Branch, OrganizationMember, OrganizationSport

from .sport_services import add_sport_fields
from .models import (
    Achievement,
    Attendance,
    Group,
    PointEvent,
    PointRule,
    Profile,
    Student,
    StudentAchievement,
    TrainingSession,
)


class GroupForm(forms.ModelForm):
    class Meta:
        model = Group
        fields = (
            'name',
            'branch',
            'organization_sport',
            'additional_trainers',
            'age_category',
            'schedule',
            'participant_limit',
            'is_active',
        )
        labels = {
            'name': 'Название группы',
            'branch': 'Филиал',
            'organization_sport': 'Спортивное направление',
            'additional_trainers': 'Дополнительные тренеры',
            'age_category': 'Возрастная категория',
            'schedule': 'Расписание',
            'participant_limit': 'Лимит участников',
            'is_active': 'Активна',
        }
        widgets = {
            'name': forms.TextInput(
                attrs={
                    'class': 'form-input',
                    'placeholder': 'Например: Дети группа 1',
                }
            ),
            'organization_sport': forms.Select(
                attrs={
                    'class': 'form-input',
                }
            ),
            'branch': forms.Select(attrs={'class': 'form-input'}),
            'additional_trainers': forms.SelectMultiple(
                attrs={'class': 'form-input'}
            ),
            'age_category': forms.TextInput(attrs={'class': 'form-input'}),
            'schedule': forms.Textarea(
                attrs={
                    'class': 'form-input form-textarea',
                    'rows': 3,
                }
            ),
            'participant_limit': forms.NumberInput(
                attrs={'class': 'form-input'}
            ),
            'is_active': forms.CheckboxInput(),
        }

    def __init__(self, *args, organization=None, **kwargs):
        super().__init__(*args, **kwargs)

        branch_queryset = Branch.objects.none()
        sport_queryset = OrganizationSport.objects.none()
        trainer_queryset = User.objects.none()

        if organization is not None:
            branch_queryset = Branch.objects.filter(
                organization=organization,
                is_active=True,
            )
            sport_queryset = OrganizationSport.objects.filter(
                organization=organization,
                is_active=True,
                sport__is_active=True,
            ).select_related('sport')
            trainer_ids = OrganizationMember.objects.filter(
                organization=organization,
                is_active=True,
                role__in=[
                    OrganizationMember.ROLE_OWNER,
                    OrganizationMember.ROLE_ADMIN,
                    OrganizationMember.ROLE_COACH,
                    OrganizationMember.ROLE_ASSISTANT_COACH,
                ],
            ).values_list('user_id', flat=True)
            trainer_queryset = User.objects.filter(id__in=trainer_ids)

        self.fields['branch'].queryset = branch_queryset
        self.fields['organization_sport'].queryset = sport_queryset
        self.fields['additional_trainers'].queryset = trainer_queryset

    def clean_name(self):
        name = self.cleaned_data.get('name', '').strip()

        if not name:
            raise forms.ValidationError('Название группы обязательно.')

        return name


class PointEventForm(forms.ModelForm):
    class Meta:
        model = PointEvent
        fields = (
            'point_rule',
            'training_session',
            'points',
            'category',
            'importance',
            'comment',
        )
        labels = {
            'point_rule': 'Правило начисления',
            'training_session': 'Занятие',
            'points': 'Количество очков',
            'category': 'Категория',
            'importance': 'Важность',
            'comment': 'Комментарий',
        }
        widgets = {
            'point_rule': forms.Select(attrs={'class': 'form-input'}),
            'training_session': forms.Select(attrs={'class': 'form-input'}),
            'points': forms.NumberInput(
                attrs={
                    'class': 'form-input',
                    'placeholder': 'Например: 30',
                }
            ),
            'comment': forms.Textarea(
                attrs={
                    'class': 'form-input form-textarea',
                    'placeholder': 'Например: Выучил бросок через бедро',
                    'rows': 4,
                }
            ),
            'category': forms.Select(attrs={'class': 'form-input'}),
            'importance': forms.Select(attrs={'class': 'form-input'}),
        }

    def __init__(self, *args, student=None, organization=None, **kwargs):
        super().__init__(*args, **kwargs)

        if student is None and self.instance is not None:
            student = self.instance.athlete or self.instance.student

        if organization is None and student is not None:
            organization = student.organization

        if student is not None:
            self.instance.student = student
            self.instance.athlete = student

            if self.instance.group_id is None:
                self.instance.group = student.group

        if organization is not None:
            self.instance.organization = organization

        self.fields['point_rule'].queryset = PointRule.objects.none()
        self.fields['training_session'].queryset = TrainingSession.objects.none()
        self.fields['point_rule'].required = False
        self.fields['training_session'].required = False

        if student is not None and organization is not None:
            organization_sport = student.group.organization_sport
            self.fields['point_rule'].queryset = (
                PointRule.objects
                .filter(organization=organization, is_active=True)
                .filter(
                    Q(organization_sport=organization_sport)
                    | Q(sport=organization_sport.sport)
                    | Q(organization_sport__isnull=True, sport__isnull=True)
                )
                .select_related('organization_sport', 'sport')
            )
            self.fields['training_session'].queryset = (
                TrainingSession.objects
                .filter(
                    organization=organization,
                    group=student.group,
                )
                .select_related('group')
            )

    def clean_comment(self):
        comment = self.cleaned_data.get('comment', '').strip()

        if not comment:
            raise forms.ValidationError('Комментарий обязателен.')

        return comment

    def clean_points(self):
        points = self.cleaned_data.get('points')

        if points is None:
            raise forms.ValidationError('Укажи количество очков.')

        if points == 0:
            raise forms.ValidationError('Нельзя начислить 0 очков.')

        return points


class TrainingSessionForm(forms.ModelForm):
    class Meta:
        model = TrainingSession
        fields = (
            'group',
            'scheduled_at',
            'duration_minutes',
            'topic',
            'notes',
            'status',
        )
        labels = {
            'group': 'Группа',
            'scheduled_at': 'Дата и время',
            'duration_minutes': 'Длительность, мин',
            'topic': 'Тема',
            'notes': 'Заметки',
            'status': 'Статус',
        }
        widgets = {
            'group': forms.Select(attrs={'class': 'form-input'}),
            'scheduled_at': forms.DateTimeInput(
                attrs={
                    'class': 'form-input',
                    'type': 'datetime-local',
                },
                format='%Y-%m-%dT%H:%M',
            ),
            'duration_minutes': forms.NumberInput(
                attrs={
                    'class': 'form-input',
                    'min': 1,
                }
            ),
            'topic': forms.TextInput(attrs={'class': 'form-input'}),
            'notes': forms.Textarea(
                attrs={
                    'class': 'form-input form-textarea',
                    'rows': 4,
                }
            ),
            'status': forms.Select(attrs={'class': 'form-input'}),
        }

    def __init__(self, *args, organization=None, coach=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['scheduled_at'].input_formats = ['%Y-%m-%dT%H:%M']
        self.fields['group'].queryset = Group.objects.none()

        if organization is not None and coach is not None:
            self.fields['group'].queryset = (
                Group.objects
                .filter(organization=organization)
                .filter(
                    Q(coach=coach)
                    | Q(additional_trainers=coach)
                )
                .select_related('branch', 'organization_sport')
                .distinct()
            )

    def clean_duration_minutes(self):
        duration_minutes = self.cleaned_data.get('duration_minutes')

        if duration_minutes is None or duration_minutes < 1:
            raise forms.ValidationError('Укажи длительность занятия.')

        return duration_minutes


class AttendanceBulkForm(forms.Form):
    def __init__(self, *args, session=None, athletes=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.session = session
        self.athletes = list(athletes or [])
        self.rows = []

        for athlete in self.athletes:
            attendance = getattr(athlete, 'session_attendance', None)
            status_initial = Attendance.STATUS_UNMARKED
            comment_initial = ''

            if attendance is not None:
                status_initial = attendance.status
                comment_initial = attendance.comment

            status_field_name = f'status_{athlete.id}'
            comment_field_name = f'comment_{athlete.id}'

            self.fields[status_field_name] = forms.ChoiceField(
                label=f'{athlete.first_name} {athlete.last_name}',
                choices=Attendance.STATUS_CHOICES,
                initial=status_initial,
                widget=forms.Select(attrs={'class': 'form-input'}),
            )
            self.fields[comment_field_name] = forms.CharField(
                label='Комментарий',
                required=False,
                initial=comment_initial,
                widget=forms.TextInput(attrs={'class': 'form-input'}),
            )
            self.rows.append(
                {
                    'athlete': athlete,
                    'status_field': self[status_field_name],
                    'comment_field': self[comment_field_name],
                }
            )

    def get_attendance_updates(self):
        updates = []

        for athlete in self.athletes:
            updates.append(
                {
                    'athlete': athlete,
                    'status': self.cleaned_data[f'status_{athlete.id}'],
                    'comment': self.cleaned_data.get(
                        f'comment_{athlete.id}',
                        '',
                    ),
                }
            )

        return updates


class StudentAchievementForm(forms.ModelForm):
    class Meta:
        model = StudentAchievement
        fields = ('achievement', 'coach_comment')
        labels = {
            'achievement': 'Достижение',
            'coach_comment': 'Комментарий тренера',
        }
        widgets = {
            'achievement': forms.Select(
                attrs={
                    'class': 'form-input',
                }
            ),
            'coach_comment': forms.Textarea(
                attrs={
                    'class': 'form-input form-textarea',
                    'rows': 3,
                }
            ),
        }

    def __init__(self, *args, student=None, organization=None, **kwargs):
        super().__init__(*args, **kwargs)

        if student is not None:
            awarded_ids = student.student_achievements.values_list(
                'achievement_id',
                flat=True,
            )

            queryset = Achievement.objects.exclude(id__in=awarded_ids)

            if organization is None:
                organization = student.organization

            if organization is not None:
                organization_sport = student.group.organization_sport
                queryset = queryset.filter(
                    Q(organization=organization)
                    | Q(organization__isnull=True)
                ).filter(
                    Q(organization_sport=organization_sport)
                    | Q(sport=organization_sport.sport)
                    | Q(organization_sport__isnull=True, sport__isnull=True)
                )

            self.fields['achievement'].queryset = queryset


class StudentCreateForm(forms.Form):
    username = forms.CharField(
        label='Логин ученика',
        max_length=150,
        required=False,
        widget=forms.TextInput(
            attrs={
                'class': 'form-input',
                'placeholder': 'Например: ivan_petrov',
            }
        )
    )
    password = forms.CharField(
        label='Пароль ученика',
        required=False,
        widget=forms.PasswordInput(
            attrs={
                'class': 'form-input',
                'placeholder': 'Минимум 8 символов',
            }
        )
    )
    first_name = forms.CharField(
        label='Имя',
        max_length=100,
        widget=forms.TextInput(
            attrs={
                'class': 'form-input',
                'placeholder': 'Иван',
            }
        )
    )
    last_name = forms.CharField(
        label='Фамилия',
        max_length=100,
        widget=forms.TextInput(
            attrs={
                'class': 'form-input',
                'placeholder': 'Петров',
            }
        )
    )
    age = forms.IntegerField(
        label='Возраст',
        min_value=3,
        max_value=100,
        widget=forms.NumberInput(
            attrs={
                'class': 'form-input',
                'placeholder': '12',
            }
        )
    )
    belt = forms.ChoiceField(
        label='Пояс',
        choices=Student.BELT_CHOICES,
        widget=forms.Select(
            attrs={
                'class': 'form-input',
            }
        )
    )
    birth_date = forms.DateField(
        label='Дата рождения',
        required=False,
        widget=forms.DateInput(
            attrs={
                'class': 'form-input',
                'type': 'date',
            }
        ),
    )
    gender = forms.ChoiceField(
        label='Пол',
        required=False,
        choices=[('', 'Не указан')] + Student.GENDER_CHOICES,
        widget=forms.Select(attrs={'class': 'form-input'}),
    )
    notes = forms.CharField(
        label='Заметки',
        required=False,
        widget=forms.Textarea(
            attrs={
                'class': 'form-input form-textarea',
                'rows': 3,
            }
        ),
    )
    emergency_contact = forms.CharField(
        label='Экстренный контакт',
        required=False,
        widget=forms.Textarea(
            attrs={
                'class': 'form-input form-textarea',
                'rows': 3,
            }
        ),
    )
    medical_restrictions = forms.CharField(
        label='Медицинские ограничения',
        required=False,
        widget=forms.Textarea(
            attrs={
                'class': 'form-input form-textarea',
                'rows': 3,
            }
        ),
    )

    def __init__(self, *args, group=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.group = group

        self.fields.pop('belt')

        if group is not None:
            add_sport_fields(self, group)

    def clean_username(self):
        username = self.cleaned_data.get('username', '').strip()

        if username and User.objects.filter(username=username).exists():
            raise forms.ValidationError('Пользователь с таким логином уже есть.')

        return username

    def clean_password(self):
        password = self.cleaned_data.get('password', '')

        if password and len(password) < 8:
            raise forms.ValidationError('Пароль должен быть минимум 8 символов.')

        return password

    def clean(self):
        cleaned_data = super().clean()
        username = cleaned_data.get('username')
        password = cleaned_data.get('password')

        if bool(username) != bool(password):
            raise forms.ValidationError(
                'Укажи логин и пароль вместе или оставь оба поля пустыми.'
            )

        return cleaned_data


class StudentUpdateForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = (
            'first_name',
            'last_name',
            'age',
            'birth_date',
            'gender',
            'status',
            'notes',
            'emergency_contact',
            'medical_restrictions',
        )
        labels = {
            'first_name': 'Имя',
            'last_name': 'Фамилия',
            'age': 'Возраст',
            'birth_date': 'Дата рождения',
            'gender': 'Пол',
            'status': 'Статус',
            'notes': 'Заметки',
            'emergency_contact': 'Экстренный контакт',
            'medical_restrictions': 'Медицинские ограничения',
        }
        widgets = {
            'first_name': forms.TextInput(
                attrs={
                    'class': 'form-input',
                }
            ),
            'last_name': forms.TextInput(
                attrs={
                    'class': 'form-input',
                }
            ),
            'age': forms.NumberInput(
                attrs={
                    'class': 'form-input',
                }
            ),
            'birth_date': forms.DateInput(
                attrs={
                    'class': 'form-input',
                    'type': 'date',
                }
            ),
            'gender': forms.Select(attrs={'class': 'form-input'}),
            'status': forms.Select(attrs={'class': 'form-input'}),
            'notes': forms.Textarea(
                attrs={
                    'class': 'form-input form-textarea',
                    'rows': 3,
                }
            ),
            'emergency_contact': forms.Textarea(
                attrs={
                    'class': 'form-input form-textarea',
                    'rows': 3,
                }
            ),
            'medical_restrictions': forms.Textarea(
                attrs={
                    'class': 'form-input form-textarea',
                    'rows': 3,
                }
            ),
        }

    def __init__(self, *args, group=None, **kwargs):
        super().__init__(*args, **kwargs)

        if group is None and self.instance is not None:
            group = self.instance.group

        self.group = group

        if group is not None:
            add_sport_fields(self, group, student=self.instance)

    def clean_age(self):
        age = self.cleaned_data.get('age')

        if age < 3 or age > 100:
            raise forms.ValidationError('Возраст должен быть от 3 до 100.')

        return age


class StudentPasswordChangeForm(forms.Form):
    password = forms.CharField(
        label='Новый пароль',
        widget=forms.PasswordInput(
            attrs={
                'class': 'form-input',
                'placeholder': 'Минимум 8 символов',
            }
        )
    )
    password_repeat = forms.CharField(
        label='Повторите пароль',
        widget=forms.PasswordInput(
            attrs={
                'class': 'form-input',
                'placeholder': 'Введите пароль ещё раз',
            }
        )
    )

    def clean_password(self):
        password = self.cleaned_data.get('password', '')

        if len(password) < 8:
            raise forms.ValidationError('Пароль должен быть минимум 8 символов.')

        return password

    def clean(self):
        cleaned_data = super().clean()

        password = cleaned_data.get('password')
        password_repeat = cleaned_data.get('password_repeat')

        if password and password_repeat and password != password_repeat:
            raise forms.ValidationError('Пароли не совпадают.')

        return cleaned_data


class StudentAvatarForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = ('avatar_emoji',)
        labels = {
            'avatar_emoji': 'Выберите аватар',
        }
        widgets = {
            'avatar_emoji': forms.RadioSelect(
                attrs={
                    'class': 'avatar-radio-list',
                }
            ),
        }
