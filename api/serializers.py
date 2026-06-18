from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied, ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from activity_detection.models import ActivityAlert
from dojo.models import (
    Achievement,
    Attendance,
    AthleteGroupMembership,
    Group,
    PointEvent,
    PointRule,
    Student,
    TrainingSession,
)
from dojo.services import (
    award_student_achievement,
    create_point_event,
    create_training_session,
    get_athlete_attendance_summary,
    get_group_attendance_summary,
    recalculate_student_points,
    save_session_attendance,
    update_training_session,
)
from organizations.models import Branch, Organization, OrganizationSport
from organizations.services import ensure_limit_available


def raise_drf_validation(error):
    if hasattr(error, 'message_dict'):
        raise serializers.ValidationError(error.message_dict)

    raise serializers.ValidationError(error.messages)


class TenantModelSerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(read_only=True)

    def get_organization(self):
        return self.context['organization']

    def validate(self, attrs):
        attrs = super().validate(attrs)
        organization = self.get_organization()

        for field_name in ('organization', 'organization_id'):
            value = self.initial_data.get(field_name)

            if value and str(value) not in (str(organization.id), organization.slug):
                raise serializers.ValidationError({
                    field_name: 'Object must belong to the selected organization.'
                })

        return attrs


class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = (
            'id',
            'name',
            'slug',
            'contact_email',
            'phone',
            'timezone',
            'country',
            'interface_language',
            'subscription_status',
            'trial_ends_at',
            'is_active',
            'created_at',
            'updated_at',
        )
        read_only_fields = (
            'subscription_status',
            'trial_ends_at',
            'is_active',
            'created_at',
            'updated_at',
        )


class GroupSerializer(TenantModelSerializer):
    branch = serializers.PrimaryKeyRelatedField(queryset=Branch.objects.none())
    organization_sport = serializers.PrimaryKeyRelatedField(
        queryset=OrganizationSport.objects.none()
    )
    coach = serializers.PrimaryKeyRelatedField(read_only=True)
    additional_trainers = serializers.PrimaryKeyRelatedField(
        many=True,
        required=False,
        queryset=User.objects.none(),
    )
    attendance_summary = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Group
        fields = (
            'id',
            'organization',
            'branch',
            'organization_sport',
            'coach',
            'additional_trainers',
            'name',
            'age_category',
            'schedule',
            'participant_limit',
            'is_active',
            'created_at',
            'attendance_summary',
        )
        read_only_fields = ('created_at',)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        organization = self.context.get('organization')

        if organization is None:
            return

        self.fields['branch'].queryset = Branch.objects.filter(
            organization=organization,
            is_active=True,
        )
        self.fields['organization_sport'].queryset = (
            OrganizationSport.objects.filter(
                organization=organization,
                is_active=True,
                sport__is_active=True,
            )
        )
        self.fields['additional_trainers'].queryset = User.objects.filter(
            organization_memberships__organization=organization,
            organization_memberships__is_active=True,
            organization_memberships__role__in=(
                'owner',
                'admin',
                'coach',
                'assistant_coach',
            ),
        ).distinct()

    def get_attendance_summary(self, obj):
        return get_group_attendance_summary(obj)

    def create(self, validated_data):
        additional_trainers = validated_data.pop('additional_trainers', [])
        group = Group.objects.create(
            organization=self.get_organization(),
            coach=self.context['request'].user,
            **validated_data,
        )
        group.additional_trainers.set(additional_trainers)

        return group

    def update(self, instance, validated_data):
        additional_trainers = validated_data.pop('additional_trainers', None)
        instance = super().update(instance, validated_data)

        if additional_trainers is not None:
            instance.additional_trainers.set(additional_trainers)

        return instance


class AthleteSerializer(TenantModelSerializer):
    group = serializers.PrimaryKeyRelatedField(queryset=Group.objects.none())
    attendance_summary = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Student
        fields = (
            'id',
            'organization',
            'user',
            'group',
            'first_name',
            'last_name',
            'age',
            'birth_date',
            'gender',
            'photo',
            'status',
            'joined_at',
            'notes',
            'total_points',
            'belt',
            'sport_level',
            'avatar_emoji',
            'sport_data',
            'created_at',
            'updated_at',
            'attendance_summary',
        )
        read_only_fields = (
            'user',
            'total_points',
            'created_at',
            'updated_at',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        organization = self.context.get('organization')

        if organization is not None:
            self.fields['group'].queryset = Group.objects.filter(
                organization=organization,
                is_active=True,
            )

    def get_attendance_summary(self, obj):
        return get_athlete_attendance_summary(obj)

    @transaction.atomic
    def create(self, validated_data):
        group = validated_data['group']
        ensure_limit_available(self.get_organization(), 'athletes')
        athlete = Student.objects.create(
            organization=self.get_organization(),
            **validated_data,
        )
        AthleteGroupMembership.objects.get_or_create(
            athlete=athlete,
            group=group,
            defaults={
                'joined_at': athlete.joined_at,
                'is_active': True,
            },
        )

        return athlete


class TrainingSessionSerializer(TenantModelSerializer):
    group = serializers.PrimaryKeyRelatedField(queryset=Group.objects.none())
    coach = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = TrainingSession
        fields = (
            'id',
            'organization',
            'group',
            'coach',
            'scheduled_at',
            'duration_minutes',
            'topic',
            'notes',
            'status',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        organization = self.context.get('organization')

        if organization is not None:
            self.fields['group'].queryset = Group.objects.filter(
                organization=organization,
                is_active=True,
            )

    def create(self, validated_data):
        try:
            return create_training_session(
                self.get_organization(),
                self.context['request'].user,
                validated_data,
            )
        except PermissionDenied:
            raise serializers.ValidationError('Coach cannot manage this group.')

    def update(self, instance, validated_data):
        try:
            return update_training_session(
                instance,
                self.context['request'].user,
                validated_data,
            )
        except PermissionDenied:
            raise serializers.ValidationError('Coach cannot manage this group.')


class AttendanceSerializer(serializers.ModelSerializer):
    session = serializers.PrimaryKeyRelatedField(queryset=TrainingSession.objects.none())
    athlete = serializers.PrimaryKeyRelatedField(queryset=Student.objects.none())
    marked_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Attendance
        fields = (
            'id',
            'session',
            'athlete',
            'status',
            'marked_by',
            'marked_at',
            'comment',
        )
        read_only_fields = ('marked_by', 'marked_at')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        organization = self.context.get('organization')

        if organization is not None:
            self.fields['session'].queryset = TrainingSession.objects.filter(
                organization=organization,
            )
            self.fields['athlete'].queryset = Student.objects.filter(
                organization=organization,
            ).exclude(status=Student.STATUS_ARCHIVED)

    def create(self, validated_data):
        session = validated_data['session']

        try:
            save_session_attendance(
                session,
                self.context['request'].user,
                [validated_data],
            )
        except PermissionDenied:
            raise serializers.ValidationError(
                'Athlete must belong to the session group.'
            )

        return Attendance.objects.get(
            session=session,
            athlete=validated_data['athlete'],
        )

    def update(self, instance, validated_data):
        for field_name in ('session', 'athlete'):
            if field_name in validated_data and validated_data[field_name] != getattr(instance, field_name):
                raise serializers.ValidationError({
                    field_name: 'Changing session or athlete is not allowed.'
                })

        instance.status = validated_data.get('status', instance.status)
        instance.comment = validated_data.get('comment', instance.comment)
        instance.marked_by = self.context['request'].user
        instance.marked_at = timezone.now()

        try:
            instance.full_clean()
        except DjangoValidationError as error:
            raise_drf_validation(error)

        instance.save()

        return instance


class PointEventSerializer(TenantModelSerializer):
    athlete = serializers.PrimaryKeyRelatedField(queryset=Student.objects.none())
    group = serializers.PrimaryKeyRelatedField(read_only=True)
    training_session = serializers.PrimaryKeyRelatedField(
        allow_null=True,
        required=False,
        queryset=TrainingSession.objects.none(),
    )
    point_rule = serializers.PrimaryKeyRelatedField(
        allow_null=True,
        required=False,
        queryset=PointRule.objects.none(),
    )
    coach = serializers.PrimaryKeyRelatedField(read_only=True)
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = PointEvent
        fields = (
            'id',
            'organization',
            'athlete',
            'group',
            'training_session',
            'point_rule',
            'coach',
            'created_by',
            'points',
            'category',
            'importance',
            'comment',
            'created_at',
            'updated_at',
        )
        read_only_fields = (
            'group',
            'coach',
            'created_by',
            'created_at',
            'updated_at',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        organization = self.context.get('organization')

        if organization is None:
            return

        self.fields['athlete'].queryset = Student.objects.filter(
            organization=organization,
        ).exclude(status=Student.STATUS_ARCHIVED)
        self.fields['training_session'].queryset = TrainingSession.objects.filter(
            organization=organization,
        )
        self.fields['point_rule'].queryset = PointRule.objects.filter(
            organization=organization,
            is_active=True,
        )

    def create(self, validated_data):
        athlete = validated_data.pop('athlete')

        try:
            return create_point_event(
                athlete,
                self.context['request'].user,
                validated_data,
            )
        except PermissionDenied:
            raise serializers.ValidationError(
                'Point event objects must belong to one organization.'
            )

    def update(self, instance, validated_data):
        old_athlete = instance.athlete or instance.student
        athlete = validated_data.get('athlete', old_athlete)
        instance.student = athlete
        instance.athlete = athlete
        instance.training_session = validated_data.get(
            'training_session',
            instance.training_session,
        )
        instance.point_rule = validated_data.get('point_rule', instance.point_rule)
        instance.points = validated_data.get('points', instance.points)
        instance.category = validated_data.get('category', instance.category)
        instance.importance = validated_data.get('importance', instance.importance)
        instance.comment = validated_data.get('comment', instance.comment)
        instance.organization = athlete.organization
        instance.group = (
            instance.training_session.group
            if instance.training_session_id
            else athlete.group
        )

        try:
            instance.full_clean()
        except DjangoValidationError as error:
            raise_drf_validation(error)

        instance.save()
        recalculate_student_points(old_athlete)
        recalculate_student_points(athlete)

        return instance


class AchievementSerializer(TenantModelSerializer):
    organization_sport = serializers.PrimaryKeyRelatedField(
        allow_null=True,
        required=False,
        queryset=OrganizationSport.objects.none(),
    )

    class Meta:
        model = Achievement
        fields = (
            'id',
            'organization',
            'organization_sport',
            'sport',
            'title',
            'description',
            'icon',
            'importance',
        )
        read_only_fields = ('sport',)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        organization = self.context.get('organization')

        if organization is not None:
            self.fields['organization_sport'].queryset = (
                OrganizationSport.objects.filter(
                    organization=organization,
                    is_active=True,
                )
            )

    def create(self, validated_data):
        organization_sport = validated_data.get('organization_sport')
        achievement = Achievement(
            organization=self.get_organization(),
            sport=organization_sport.sport if organization_sport else None,
            **validated_data,
        )

        try:
            achievement.full_clean()
        except DjangoValidationError as error:
            raise_drf_validation(error)

        achievement.save()

        return achievement


class AwardAchievementSerializer(serializers.Serializer):
    athlete = serializers.PrimaryKeyRelatedField(queryset=Student.objects.none())
    achievement = serializers.PrimaryKeyRelatedField(queryset=Achievement.objects.none())
    coach_comment = serializers.CharField(required=False, allow_blank=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        organization = self.context.get('organization')

        if organization is None:
            return

        self.fields['athlete'].queryset = Student.objects.filter(
            organization=organization,
        ).exclude(status=Student.STATUS_ARCHIVED)
        self.fields['achievement'].queryset = Achievement.objects.filter(
            organization=organization,
        )

    def create(self, validated_data):
        try:
            return award_student_achievement(
                validated_data['athlete'],
                validated_data['achievement'],
                self.context['request'].user,
                validated_data.get('coach_comment', ''),
            )
        except PermissionDenied:
            raise serializers.ValidationError(
                'Achievement must match athlete organization and sport.'
            )


class ActivityAlertSerializer(TenantModelSerializer):
    class Meta:
        model = ActivityAlert
        fields = (
            'id',
            'organization',
            'athlete',
            'group',
            'sport',
            'risk_level',
            'status',
            'title',
            'explanation',
            'metrics_snapshot',
            'model_version',
            'created_at',
            'resolved_at',
            'resolved_by',
            'resolution_reason',
            'coach_feedback',
        )
        read_only_fields = (
            'organization',
            'athlete',
            'group',
            'sport',
            'risk_level',
            'title',
            'explanation',
            'metrics_snapshot',
            'model_version',
            'created_at',
            'resolved_at',
            'resolved_by',
        )

    def update(self, instance, validated_data):
        status = validated_data.get('status', instance.status)

        if status == ActivityAlert.STATUS_RESOLVED:
            return instance.resolve(
                self.context['request'].user,
                validated_data.get('resolution_reason', ''),
                validated_data.get('coach_feedback', ''),
            )

        instance.status = status
        instance.resolution_reason = validated_data.get(
            'resolution_reason',
            instance.resolution_reason,
        )
        instance.coach_feedback = validated_data.get(
            'coach_feedback',
            instance.coach_feedback,
        )
        instance.save(update_fields=['status', 'resolution_reason', 'coach_feedback'])

        return instance
