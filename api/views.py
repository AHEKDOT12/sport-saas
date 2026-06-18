from django.db.models import Count, Sum
from django.http import Http404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated, SAFE_METHODS
from rest_framework.response import Response
from rest_framework.views import APIView

from activity_detection.models import ActivityAlert
from dojo.models import (
    Achievement,
    Attendance,
    Group,
    PointEvent,
    Student,
    StudentAchievement,
    TrainingSession,
)
from organizations.models import Organization, OrganizationMember

from .permissions import OrganizationWritePermission
from .serializers import (
    ActivityAlertSerializer,
    AthleteSerializer,
    AttendanceSerializer,
    AwardAchievementSerializer,
    GroupSerializer,
    OrganizationSerializer,
    PointEventSerializer,
    TrainingSessionSerializer,
    AchievementSerializer,
)
from .tenant import (
    ADMIN_ROLES,
    WRITE_ROLES,
    get_user_organizations,
    resolve_request_organization,
    user_has_organization_role,
)


class OrganizationContextMixin:
    permission_classes = (IsAuthenticated, OrganizationWritePermission)
    write_roles = WRITE_ROLES

    def get_organization(self):
        if not hasattr(self, '_api_organization'):
            self._api_organization = resolve_request_organization(self.request)

        return self._api_organization

    def get_serializer_context(self):
        context = super().get_serializer_context()
        request = getattr(self, 'request', None)

        if request is None or not getattr(request, 'user', None):
            context['organization'] = None

            return context

        try:
            context['organization'] = self.get_organization()
        except Http404:
            context['organization'] = None

        return context

    def check_permissions(self, request):
        super().check_permissions(request)

        if request.method not in SAFE_METHODS:
            organization = self.get_organization()

            if not user_has_organization_role(
                request.user,
                organization,
                self.write_roles,
            ):
                raise PermissionDenied(
                    'You do not have permission to modify this organization.'
                )

    def perform_create(self, serializer):
        serializer.save()


class OrganizationViewSet(viewsets.ModelViewSet):
    serializer_class = OrganizationSerializer
    permission_classes = (IsAuthenticated,)
    write_roles = ADMIN_ROLES

    def get_queryset(self):
        return get_user_organizations(self.request.user).order_by('name')

    def check_permissions(self, request):
        super().check_permissions(request)

        if request.method in SAFE_METHODS or request.method == 'POST':
            return

        organization = self.get_object()

        if not user_has_organization_role(
            request.user,
            organization,
            self.write_roles,
        ):
            raise PermissionDenied(
                'Only organization admins can modify organization settings.'
            )

    def perform_create(self, serializer):
        organization = serializer.save(owner=self.request.user)
        OrganizationMember.objects.create(
            organization=organization,
            user=self.request.user,
            role=OrganizationMember.ROLE_OWNER,
        )


class GroupViewSet(OrganizationContextMixin, viewsets.ModelViewSet):
    serializer_class = GroupSerializer

    def get_queryset(self):
        return (
            Group.objects
            .filter(organization=self.get_organization(), is_active=True)
            .select_related('branch', 'organization_sport', 'coach')
            .prefetch_related('additional_trainers')
        )


class AthleteViewSet(OrganizationContextMixin, viewsets.ModelViewSet):
    serializer_class = AthleteSerializer

    def get_queryset(self):
        return (
            Student.objects
            .filter(organization=self.get_organization())
            .exclude(status=Student.STATUS_ARCHIVED)
            .select_related('user', 'group')
        )


class TrainingSessionViewSet(OrganizationContextMixin, viewsets.ModelViewSet):
    serializer_class = TrainingSessionSerializer

    def get_queryset(self):
        return (
            TrainingSession.objects
            .filter(organization=self.get_organization())
            .select_related('group', 'coach')
        )


class AttendanceViewSet(OrganizationContextMixin, viewsets.ModelViewSet):
    serializer_class = AttendanceSerializer

    def get_queryset(self):
        return (
            Attendance.objects
            .filter(session__organization=self.get_organization())
            .select_related('session', 'athlete', 'marked_by')
        )


class PointEventViewSet(OrganizationContextMixin, viewsets.ModelViewSet):
    serializer_class = PointEventSerializer

    def get_queryset(self):
        return (
            PointEvent.objects
            .filter(organization=self.get_organization())
            .select_related(
                'athlete',
                'student',
                'group',
                'training_session',
                'point_rule',
                'coach',
                'created_by',
            )
        )


class AchievementViewSet(OrganizationContextMixin, viewsets.ModelViewSet):
    serializer_class = AchievementSerializer

    def get_queryset(self):
        organization = self.get_organization()

        return (
            Achievement.objects
            .filter(organization=organization)
            .select_related('organization_sport', 'sport')
        )

    @action(detail=False, methods=['post'], url_path='award')
    def award(self, request):
        serializer = AwardAchievementSerializer(
            data=request.data,
            context=self.get_serializer_context(),
        )
        serializer.is_valid(raise_exception=True)
        student_achievement = serializer.save()

        return Response(
            {
                'id': student_achievement.id,
                'athlete': student_achievement.student_id,
                'achievement': student_achievement.achievement_id,
                'awarded_at': student_achievement.awarded_at,
            },
            status=status.HTTP_201_CREATED,
        )


class ActivityAlertViewSet(
    OrganizationContextMixin,
    viewsets.ReadOnlyModelViewSet,
):
    serializer_class = ActivityAlertSerializer
    write_roles = WRITE_ROLES

    def get_queryset(self):
        return (
            ActivityAlert.objects
            .filter(organization=self.get_organization())
            .select_related('athlete', 'group', 'sport', 'resolved_by')
        )

    @action(detail=True, methods=['patch'], url_path='resolve')
    def resolve(self, request, pk=None):
        if not user_has_organization_role(
            request.user,
            self.get_organization(),
            self.write_roles,
        ):
            raise PermissionDenied(
                'You do not have permission to resolve alerts.'
            )

        alert = self.get_object()
        serializer = ActivityAlertSerializer(
            alert,
            data={
                'status': ActivityAlert.STATUS_RESOLVED,
                'resolution_reason': request.data.get('resolution_reason', ''),
                'coach_feedback': request.data.get('coach_feedback', ''),
            },
            partial=True,
            context=self.get_serializer_context(),
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(serializer.data)


class AnalyticsView(OrganizationContextMixin, APIView):
    permission_classes = (IsAuthenticated, OrganizationWritePermission)

    def get_organization(self):
        if not hasattr(self, '_api_organization'):
            self._api_organization = resolve_request_organization(self.request)

        return self._api_organization

    def get(self, request):
        organization = self.get_organization()
        athletes = Student.objects.filter(organization=organization).exclude(
            status=Student.STATUS_ARCHIVED,
        )
        sessions = TrainingSession.objects.filter(organization=organization)
        attendances = Attendance.objects.filter(session__organization=organization)
        point_events = PointEvent.objects.filter(organization=organization)
        achievements = StudentAchievement.objects.filter(organization=organization)
        alerts = ActivityAlert.objects.filter(organization=organization)

        return Response({
            'organization': organization.slug,
            'groups': Group.objects.filter(
                organization=organization,
                is_active=True,
            ).count(),
            'athletes': athletes.count(),
            'sessions': sessions.count(),
            'attendance': {
                row['status']: row['count']
                for row in attendances.values('status').annotate(count=Count('id'))
            },
            'points_total': point_events.aggregate(total=Sum('points'))['total'] or 0,
            'achievements': achievements.count(),
            'activity_alerts': {
                row['risk_level']: row['count']
                for row in alerts.values('risk_level').annotate(count=Count('id'))
            },
        })


class OpenApiSchemaView(APIView):
    permission_classes = ()

    def get(self, request):
        from rest_framework.schemas.openapi import SchemaGenerator

        generator = SchemaGenerator(
            title='SportSkill API',
            url='/api/v1/',
            patterns=self._get_api_patterns(),
        )
        schema = generator.get_schema(request=request, public=True)

        if schema is None:
            raise Http404

        return Response(schema)

    def _get_api_patterns(self):
        from .urls import urlpatterns

        return urlpatterns
