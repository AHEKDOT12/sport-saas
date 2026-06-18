from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from organizations.models import Branch, Organization, OrganizationSport, Sport
from organizations.security import validate_image_upload


class Profile(models.Model):
    ROLE_COACH = 'coach'
    ROLE_STUDENT = 'student'

    ROLE_CHOICES = [
        (ROLE_COACH, 'Тренер'),
        (ROLE_STUDENT, 'Ученик'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile',
        verbose_name='Пользователь'
    )
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        verbose_name='Роль'
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name='profiles',
        verbose_name='Организация',
    )

    class Meta:
        verbose_name = 'Профиль'
        verbose_name_plural = 'Профили'

    def __str__(self):
        return f'{self.user.username} — {self.get_role_display()}'


class Group(models.Model):
    name = models.CharField(
        max_length=100,
        verbose_name='Название группы'
    )
    coach = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='judo_groups',
        verbose_name='Тренер'
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name='groups',
        verbose_name='Организация',
    )
    branch = models.ForeignKey(
        Branch,
        on_delete=models.PROTECT,
        related_name='groups',
        verbose_name='Филиал',
    )
    organization_sport = models.ForeignKey(
        OrganizationSport,
        on_delete=models.PROTECT,
        related_name='groups',
        verbose_name='Спортивное направление',
    )
    additional_trainers = models.ManyToManyField(
        User,
        blank=True,
        related_name='assistant_training_groups',
        verbose_name='Дополнительные тренеры',
    )
    age_category = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='Возрастная категория',
    )
    schedule = models.TextField(
        blank=True,
        verbose_name='Расписание',
    )
    participant_limit = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name='Лимит участников',
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name='Активна',
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания'
    )

    class Meta:
        verbose_name = 'Группа'
        verbose_name_plural = 'Группы'
        ordering = ['name']

    def __str__(self):
        return self.name


class Student(models.Model):
    GENDER_MALE = 'male'
    GENDER_FEMALE = 'female'
    GENDER_OTHER = 'other'

    GENDER_CHOICES = [
        (GENDER_MALE, 'Мужской'),
        (GENDER_FEMALE, 'Женский'),
        (GENDER_OTHER, 'Другой'),
    ]

    STATUS_ACTIVE = 'active'
    STATUS_INACTIVE = 'inactive'
    STATUS_ARCHIVED = 'archived'

    STATUS_CHOICES = [
        (STATUS_ACTIVE, 'Активен'),
        (STATUS_INACTIVE, 'Неактивен'),
        (STATUS_ARCHIVED, 'Архив'),
    ]

    BELT_WHITE = 'white'
    BELT_YELLOW = 'yellow'
    BELT_ORANGE = 'orange'
    BELT_GREEN = 'green'
    BELT_BLUE = 'blue'
    BELT_BROWN = 'brown'
    BELT_BLACK = 'black'

    BELT_CHOICES = [
        (BELT_WHITE, 'Белый'),
        (BELT_YELLOW, 'Жёлтый'),
        (BELT_ORANGE, 'Оранжевый'),
        (BELT_GREEN, 'Зелёный'),
        (BELT_BLUE, 'Синий'),
        (BELT_BROWN, 'Коричневый'),
        (BELT_BLACK, 'Чёрный'),
    ]

    AVATAR_CHOICES = [
        ('🥋', '🥋 Дзюдо'),
        ('💪', '💪 Сила'),
        ('🔥', '🔥 Огонь'),
        ('⚡', '⚡ Молния'),
        ('🦁', '🦁 Лев'),
        ('🐺', '🐺 Волк'),
        ('🐯', '🐯 Тигр'),
        ('🦅', '🦅 Орёл'),
        ('🐻', '🐻 Медведь'),
        ('🛡️', '🛡️ Щит'),
        ('⚔️', '⚔️ Мечи'),
        ('🏆', '🏆 Кубок'),
        ('🥇', '🥇 Золото'),
        ('🥈', '🥈 Серебро'),
        ('🥉', '🥉 Бронза'),
        ('🎯', '🎯 Цель'),
        ('🚀', '🚀 Ракета'),
        ('🌪️', '🌪️ Вихрь'),
        ('🧠', '🧠 Ум'),
        ('🗿', '🗿 Стойкость'),
        ('🏋️', '🏋️ Силач'),
        ('🤼', '🤼 Борьба'),
        ('🏃', '🏃 Скорость'),
        ('🧗', '🧗 Упорство'),
        ('🥊', '🥊 Боец'),
        ('👊', '👊 Удар'),
        ('✊', '✊ Характер'),
        ('🤜', '🤜 Напор'),
        ('🤛', '🤛 Ответ'),
        ('🦾', '🦾 Железная рука'),
        ('😤', '😤 Настрой'),
        ('😎', '😎 Уверенность'),
        ('🧘', '🧘 Самоконтроль'),
        ('🌟', '🌟 Звезда'),
        ('💎', '💎 Алмаз'),
        ('👑', '👑 Король'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='student_profile',
        verbose_name='Аккаунт ученика'
    )
    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        related_name='students',
        verbose_name='Группа'
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name='students',
        verbose_name='Организация',
    )
    first_name = models.CharField(
        max_length=100,
        verbose_name='Имя'
    )
    last_name = models.CharField(
        max_length=100,
        verbose_name='Фамилия'
    )
    age = models.PositiveSmallIntegerField(
        verbose_name='Возраст'
    )
    birth_date = models.DateField(
        null=True,
        blank=True,
        verbose_name='Дата рождения',
    )
    gender = models.CharField(
        max_length=20,
        choices=GENDER_CHOICES,
        blank=True,
        verbose_name='Пол',
    )
    photo = models.FileField(
        upload_to='athlete_photos/',
        blank=True,
        validators=[validate_image_upload],
        verbose_name='Фото',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_ACTIVE,
        verbose_name='Статус',
    )
    joined_at = models.DateTimeField(
        default=timezone.now,
        verbose_name='Дата присоединения',
    )
    notes = models.TextField(
        blank=True,
        verbose_name='Заметки',
    )
    emergency_contact = models.TextField(
        blank=True,
        verbose_name='Экстренный контакт',
    )
    medical_restrictions = models.TextField(
        blank=True,
        verbose_name='Медицинские ограничения',
    )
    total_points = models.IntegerField(
        default=0,
        verbose_name='Всего очков'
    )
    belt = models.CharField(
        max_length=20,
        choices=BELT_CHOICES,
        default=BELT_WHITE,
        verbose_name='Пояс'
    )
    sport_level = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='Спортивный уровень',
    )
    avatar_emoji = models.CharField(
        max_length=10,
        choices=AVATAR_CHOICES,
        default='🥋',
        verbose_name='Аватар'
    )
    sport_data = models.JSONField(
        default=dict,
        blank=True,
        verbose_name='Спортивные параметры',
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания'
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='Дата изменения',
    )

    class Meta:
        verbose_name = 'Ученик'
        verbose_name_plural = 'Ученики'
        ordering = ['first_name', 'last_name']

    def __str__(self):
        return f'{self.first_name} {self.last_name}'


class AthleteGroupMembership(models.Model):
    athlete = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='group_memberships',
        verbose_name='Спортсмен',
    )
    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        related_name='athlete_memberships',
        verbose_name='Группа',
    )
    joined_at = models.DateTimeField(
        default=timezone.now,
        verbose_name='Дата вступления',
    )
    left_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Дата выхода',
    )
    is_active = models.BooleanField(default=True, verbose_name='Активно')

    class Meta:
        ordering = ['group__name', 'athlete__first_name', 'athlete__last_name']
        constraints = [
            models.UniqueConstraint(
                fields=['athlete', 'group'],
                name='unique_athlete_group_membership',
            ),
        ]
        indexes = [
            models.Index(fields=['group', 'is_active']),
            models.Index(fields=['athlete', 'is_active']),
        ]
        verbose_name = 'Членство спортсмена в группе'
        verbose_name_plural = 'Членства спортсменов в группах'

    def __str__(self):
        return f'{self.athlete} — {self.group}'


class TrainingSession(models.Model):
    STATUS_SCHEDULED = 'scheduled'
    STATUS_COMPLETED = 'completed'
    STATUS_CANCELLED = 'cancelled'

    STATUS_CHOICES = [
        (STATUS_SCHEDULED, 'Запланировано'),
        (STATUS_COMPLETED, 'Проведено'),
        (STATUS_CANCELLED, 'Отменено'),
    ]

    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name='training_sessions',
        verbose_name='Организация',
    )
    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        related_name='training_sessions',
        verbose_name='Группа',
    )
    coach = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='training_sessions',
        verbose_name='Тренер',
    )
    scheduled_at = models.DateTimeField(
        verbose_name='Дата и время',
    )
    duration_minutes = models.PositiveSmallIntegerField(
        default=60,
        verbose_name='Длительность, мин',
    )
    topic = models.CharField(
        max_length=200,
        blank=True,
        verbose_name='Тема',
    )
    notes = models.TextField(
        blank=True,
        verbose_name='Заметки',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_SCHEDULED,
        verbose_name='Статус',
    )

    class Meta:
        ordering = ['-scheduled_at', '-id']
        indexes = [
            models.Index(fields=['organization', 'scheduled_at']),
            models.Index(fields=['group', 'scheduled_at']),
            models.Index(fields=['coach', 'scheduled_at']),
        ]
        verbose_name = 'Тренировочное занятие'
        verbose_name_plural = 'Тренировочные занятия'

    def __str__(self):
        return f'{self.group} — {self.scheduled_at:%Y-%m-%d %H:%M}'

    def clean(self):
        errors = {}

        if self.group_id and self.organization_id:
            if self.group.organization_id != self.organization_id:
                errors['group'] = 'Группа должна принадлежать организации занятия.'

        if self.group_id and self.coach_id:
            can_coach = (
                self.group.coach_id == self.coach_id
                or self.group.additional_trainers.filter(
                    id=self.coach_id,
                ).exists()
            )

            if not can_coach:
                errors['coach'] = 'Тренер должен быть привязан к группе занятия.'

        if errors:
            raise ValidationError(errors)


class Attendance(models.Model):
    STATUS_PRESENT = 'present'
    STATUS_ABSENT = 'absent'
    STATUS_EXCUSED = 'excused'
    STATUS_LATE = 'late'
    STATUS_EXEMPT = 'exempt'
    STATUS_UNMARKED = 'unmarked'

    STATUS_CHOICES = [
        (STATUS_PRESENT, 'Присутствовал'),
        (STATUS_ABSENT, 'Отсутствовал'),
        (STATUS_EXCUSED, 'Уважительная причина'),
        (STATUS_LATE, 'Опоздал'),
        (STATUS_EXEMPT, 'Освобождён'),
        (STATUS_UNMARKED, 'Не отмечен'),
    ]

    session = models.ForeignKey(
        TrainingSession,
        on_delete=models.CASCADE,
        related_name='attendances',
        verbose_name='Занятие',
    )
    athlete = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='attendances',
        verbose_name='Спортсмен',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_UNMARKED,
        verbose_name='Статус',
    )
    marked_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='marked_attendances',
        verbose_name='Кто отметил',
    )
    marked_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Когда отмечено',
    )
    comment = models.TextField(
        blank=True,
        verbose_name='Комментарий',
    )

    class Meta:
        ordering = ['athlete__first_name', 'athlete__last_name']
        constraints = [
            models.UniqueConstraint(
                fields=['session', 'athlete'],
                name='unique_session_athlete_attendance',
            ),
        ]
        indexes = [
            models.Index(fields=['session', 'status']),
            models.Index(fields=['athlete', 'status']),
        ]
        verbose_name = 'Посещаемость'
        verbose_name_plural = 'Посещаемость'

    def __str__(self):
        return f'{self.session} — {self.athlete}'

    def clean(self):
        errors = {}

        if self.session_id and self.athlete_id:
            if self.session.organization_id != self.athlete.organization_id:
                errors['athlete'] = 'Спортсмен должен принадлежать организации занятия.'

            is_group_member = AthleteGroupMembership.objects.filter(
                athlete=self.athlete,
                group=self.session.group,
                is_active=True,
            ).exists()

            if not is_group_member:
                errors['athlete'] = 'Спортсмен должен состоять в группе занятия.'

        if errors:
            raise ValidationError(errors)


class PointRule(models.Model):
    CATEGORY_ATTENDANCE = 'attendance'
    CATEGORY_DISCIPLINE = 'discipline'
    CATEGORY_TECHNIQUE = 'technique'
    CATEGORY_PHYSICAL = 'physical'
    CATEGORY_COMPETITION = 'competition'
    CATEGORY_PERSONAL_RECORD = 'personal_record'
    CATEGORY_TEAM_RESULT = 'team_result'
    CATEGORY_EXAM = 'exam'
    CATEGORY_OTHER = 'other'

    CATEGORY_CHOICES = [
        (CATEGORY_ATTENDANCE, 'Посещаемость'),
        (CATEGORY_DISCIPLINE, 'Дисциплина'),
        (CATEGORY_TECHNIQUE, 'Техника'),
        (CATEGORY_PHYSICAL, 'Физическая подготовка'),
        (CATEGORY_COMPETITION, 'Соревнования'),
        (CATEGORY_PERSONAL_RECORD, 'Личный рекорд'),
        (CATEGORY_TEAM_RESULT, 'Командный результат'),
        (CATEGORY_EXAM, 'Экзамен'),
        (CATEGORY_OTHER, 'Другое'),
    ]

    IMPORTANCE_SMALL = 'small'
    IMPORTANCE_MEDIUM = 'medium'
    IMPORTANCE_MAJOR = 'major'

    IMPORTANCE_CHOICES = [
        (IMPORTANCE_SMALL, 'Малое'),
        (IMPORTANCE_MEDIUM, 'Среднее'),
        (IMPORTANCE_MAJOR, 'Важное'),
    ]

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name='point_rules',
        verbose_name='Организация',
    )
    organization_sport = models.ForeignKey(
        OrganizationSport,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='point_rules',
        verbose_name='Спортивное направление организации',
    )
    sport = models.ForeignKey(
        Sport,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='point_rules',
        verbose_name='Вид спорта',
    )
    name = models.CharField(max_length=150, verbose_name='Название')
    description = models.TextField(blank=True, verbose_name='Описание')
    points = models.IntegerField(verbose_name='Очки')
    category = models.CharField(
        max_length=30,
        choices=CATEGORY_CHOICES,
        default=CATEGORY_OTHER,
        verbose_name='Категория',
    )
    importance = models.CharField(
        max_length=20,
        choices=IMPORTANCE_CHOICES,
        default=IMPORTANCE_MEDIUM,
        verbose_name='Важность',
    )
    is_active = models.BooleanField(default=True, verbose_name='Активно')
    is_default = models.BooleanField(default=False, verbose_name='По умолчанию')

    class Meta:
        ordering = ['organization__name', 'organization_sport__name', 'name']
        indexes = [
            models.Index(fields=['organization', 'category']),
            models.Index(fields=['organization_sport', 'is_active']),
            models.Index(fields=['sport', 'is_active']),
        ]
        verbose_name = 'Правило начисления баллов'
        verbose_name_plural = 'Правила начисления баллов'

    def __str__(self):
        return f'{self.name} ({self.points})'

    def clean(self):
        errors = {}

        if self.organization_sport_id:
            if self.organization_sport.organization_id != self.organization_id:
                errors['organization_sport'] = (
                    'Спортивное направление должно принадлежать организации.'
                )

            if self.sport_id and self.organization_sport.sport_id != self.sport_id:
                errors['sport'] = (
                    'Вид спорта должен совпадать со спортивным направлением.'
                )

        if errors:
            raise ValidationError(errors)


class PointEvent(models.Model):
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='point_events',
        verbose_name='Ученик'
    )
    coach = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='created_point_events',
        verbose_name='Тренер'
    )
    athlete = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='game_point_events',
        verbose_name='Спортсмен',
    )
    group = models.ForeignKey(
        Group,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='point_events',
        verbose_name='Группа',
    )
    training_session = models.ForeignKey(
        TrainingSession,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='point_events',
        verbose_name='Занятие',
    )
    point_rule = models.ForeignKey(
        PointRule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='point_events',
        verbose_name='Правило начисления',
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name='point_events',
        verbose_name='Организация',
    )
    points = models.IntegerField(
        verbose_name='Очки'
    )
    comment = models.TextField(
        verbose_name='Комментарий'
    )
    category = models.CharField(
        max_length=30,
        choices=PointRule.CATEGORY_CHOICES,
        default=PointRule.CATEGORY_OTHER,
        verbose_name='Категория',
    )
    importance = models.CharField(
        max_length=20,
        choices=PointRule.IMPORTANCE_CHOICES,
        default=PointRule.IMPORTANCE_MEDIUM,
        verbose_name='Важность',
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='created_game_point_events',
        verbose_name='Кто создал',
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата начисления'
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='Дата изменения'
    )

    class Meta:
        verbose_name = 'Начисление очков'
        verbose_name_plural = 'Начисления очков'
        ordering = ['-created_at']

    def __str__(self):
        athlete = self.athlete or self.student
        return f'{athlete}: {self.points} очков'

    def clean(self):
        errors = {}
        athlete = None

        if self.athlete_id:
            athlete = self.athlete
        elif self.student_id:
            athlete = self.student

        group = self.group if self.group_id else getattr(athlete, 'group', None)

        if athlete and athlete.organization_id != self.organization_id:
            errors['athlete'] = 'Спортсмен должен принадлежать организации.'

        if group and group.organization_id != self.organization_id:
            errors['group'] = 'Группа должна принадлежать организации.'

        if self.training_session_id:
            if self.training_session.organization_id != self.organization_id:
                errors['training_session'] = (
                    'Занятие должно принадлежать организации.'
                )

            if group and self.training_session.group_id != group.id:
                errors['training_session'] = (
                    'Занятие должно относиться к группе начисления.'
                )

        if self.point_rule_id:
            if self.point_rule.organization_id != self.organization_id:
                errors['point_rule'] = (
                    'Правило начисления должно принадлежать организации.'
                )

        if errors:
            raise ValidationError(errors)


class Achievement(models.Model):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='achievements',
        verbose_name='Организация',
    )
    organization_sport = models.ForeignKey(
        OrganizationSport,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='achievements',
        verbose_name='Спортивное направление организации',
    )
    sport = models.ForeignKey(
        Sport,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='achievements',
        verbose_name='Вид спорта',
    )
    title = models.CharField(
        max_length=100,
        verbose_name='Название'
    )
    description = models.TextField(
        blank=True,
        verbose_name='Описание'
    )
    icon = models.CharField(
        max_length=50,
        blank=True,
        verbose_name='Иконка'
    )
    importance = models.CharField(
        max_length=20,
        choices=PointRule.IMPORTANCE_CHOICES,
        default=PointRule.IMPORTANCE_MEDIUM,
        verbose_name='Важность',
    )

    class Meta:
        verbose_name = 'Достижение'
        verbose_name_plural = 'Достижения'
        ordering = ['title']

    def __str__(self):
        return self.title

    def clean(self):
        errors = {}

        if self.organization_sport_id:
            if self.organization_id is None:
                errors['organization'] = (
                    'Шаблон спортивного направления должен иметь организацию.'
                )
            elif self.organization_sport.organization_id != self.organization_id:
                errors['organization_sport'] = (
                    'Спортивное направление должно принадлежать организации.'
                )

            if self.sport_id and self.organization_sport.sport_id != self.sport_id:
                errors['sport'] = (
                    'Вид спорта должен совпадать со спортивным направлением.'
                )

        if errors:
            raise ValidationError(errors)


class StudentAchievement(models.Model):
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='student_achievements',
        verbose_name='Ученик'
    )
    achievement = models.ForeignKey(
        Achievement,
        on_delete=models.CASCADE,
        related_name='student_achievements',
        verbose_name='Достижение'
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name='student_achievements',
        verbose_name='Организация',
    )
    awarded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='Кем выдано'
    )
    awarded_at = models.DateTimeField(
        default=timezone.now,
        verbose_name='Дата выдачи'
    )
    importance = models.CharField(
        max_length=20,
        choices=PointRule.IMPORTANCE_CHOICES,
        default=PointRule.IMPORTANCE_MEDIUM,
        verbose_name='Важность',
    )
    coach_comment = models.TextField(
        blank=True,
        verbose_name='Комментарий тренера',
    )

    class Meta:
        verbose_name = 'Достижение ученика'
        verbose_name_plural = 'Достижения учеников'
        unique_together = ('student', 'achievement')
        ordering = ['-awarded_at']

    def __str__(self):
        return f'{self.student} — {self.achievement}'
