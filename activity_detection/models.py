from django.conf import settings
from django.db import models
from django.utils import timezone

from dojo.models import Group, Student
from organizations.models import Organization, Sport


class ActivityDetectionSettings(models.Model):
    organization = models.OneToOneField(
        Organization,
        on_delete=models.CASCADE,
        related_name='activity_detection_settings',
        verbose_name='Организация',
    )
    attendance_decline_percent = models.PositiveSmallIntegerField(
        default=30,
        verbose_name='Порог снижения посещаемости, %',
    )
    consecutive_absences_threshold = models.PositiveSmallIntegerField(
        default=3,
        verbose_name='Порог пропусков подряд',
    )
    points_decline_percent = models.PositiveSmallIntegerField(
        default=40,
        verbose_name='Порог снижения баллов, %',
    )
    inactivity_days_threshold = models.PositiveSmallIntegerField(
        default=14,
        verbose_name='Дней без активности',
    )
    achievement_inactivity_days_threshold = models.PositiveSmallIntegerField(
        default=20,
        verbose_name='Дней без достижений',
    )
    minimum_marked_sessions = models.PositiveSmallIntegerField(
        default=3,
        verbose_name='Минимум отмеченных занятий',
    )
    minimum_tenure_days = models.PositiveSmallIntegerField(
        default=14,
        verbose_name='Минимальный стаж, дней',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создано')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Обновлено')

    class Meta:
        ordering = ['organization__name']
        verbose_name = 'Настройки Activity Decline Detection'
        verbose_name_plural = 'Настройки Activity Decline Detection'

    def __str__(self):
        return f'Activity settings: {self.organization}'


class ActivityAlert(models.Model):
    RISK_INSUFFICIENT_DATA = 'insufficient_data'
    RISK_LOW = 'low'
    RISK_MEDIUM = 'medium'
    RISK_HIGH = 'high'

    RISK_CHOICES = [
        (RISK_INSUFFICIENT_DATA, 'Недостаточно данных'),
        (RISK_LOW, 'Низкий'),
        (RISK_MEDIUM, 'Средний'),
        (RISK_HIGH, 'Высокий'),
    ]

    STATUS_OPEN = 'open'
    STATUS_RESOLVED = 'resolved'
    STATUS_DISMISSED = 'dismissed'

    STATUS_CHOICES = [
        (STATUS_OPEN, 'Открыто'),
        (STATUS_RESOLVED, 'Решено'),
        (STATUS_DISMISSED, 'Отклонено'),
    ]

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name='activity_alerts',
        verbose_name='Организация',
    )
    athlete = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='activity_alerts',
        verbose_name='Спортсмен',
    )
    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        related_name='activity_alerts',
        verbose_name='Группа',
    )
    sport = models.ForeignKey(
        Sport,
        on_delete=models.PROTECT,
        related_name='activity_alerts',
        verbose_name='Вид спорта',
    )
    risk_level = models.CharField(
        max_length=30,
        choices=RISK_CHOICES,
        verbose_name='Уровень риска',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_OPEN,
        verbose_name='Статус',
    )
    title = models.CharField(max_length=200, verbose_name='Заголовок')
    explanation = models.TextField(verbose_name='Объяснение')
    metrics_snapshot = models.JSONField(
        default=dict,
        blank=True,
        verbose_name='Снимок метрик',
    )
    model_version = models.CharField(
        max_length=50,
        default='rules-v1',
        verbose_name='Версия модели',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создано')
    resolved_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Когда решено',
    )
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='resolved_activity_alerts',
        verbose_name='Кем решено',
    )
    resolution_reason = models.TextField(
        blank=True,
        verbose_name='Причина решения',
    )
    coach_feedback = models.TextField(
        blank=True,
        verbose_name='Обратная связь тренера',
    )

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['organization', 'status']),
            models.Index(fields=['athlete', 'status']),
            models.Index(fields=['risk_level', 'status']),
        ]
        verbose_name = 'Предупреждение активности'
        verbose_name_plural = 'Предупреждения активности'

    def __str__(self):
        return f'{self.athlete}: {self.get_risk_level_display()}'

    def resolve(self, user, reason='', feedback=''):
        from organizations.audit import log_audit_event
        from organizations.models import AuditLog

        self.status = self.STATUS_RESOLVED
        self.resolved_at = timezone.now()
        self.resolved_by = user
        self.resolution_reason = reason
        self.coach_feedback = feedback
        self.save(
            update_fields=[
                'status',
                'resolved_at',
                'resolved_by',
                'resolution_reason',
                'coach_feedback',
            ]
        )
        log_audit_event(
            AuditLog.EVENT_ALERT_CLOSED,
            organization=self.organization,
            actor=user,
            target=self,
            metadata={
                'reason': reason,
                'feedback': feedback,
                'risk_level': self.risk_level,
            },
        )

        return self

# Create your models here.
