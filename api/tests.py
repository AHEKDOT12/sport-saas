from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from activity_detection.models import ActivityAlert
from dojo.models import (
    Achievement,
    Attendance,
    AthleteGroupMembership,
    Group,
    PointEvent,
    PointRule,
    Profile,
    Student,
    TrainingSession,
)
from organizations.models import (
    Branch,
    Organization,
    OrganizationMember,
    OrganizationSport,
    Sport,
)


class SportSkillApiTenantTests(APITestCase):
    def setUp(self):
        self.coach_a = self.create_user('api-coach-a')
        self.coach_b = self.create_user('api-coach-b')
        self.viewer_a = self.create_user('api-viewer-a')
        self.athlete_user_a = self.create_user('api-athlete-a')

        self.organization_a = self.create_organization(
            'API Organization A',
            'api-org-a',
            self.coach_a,
        )
        self.organization_b = self.create_organization(
            'API Organization B',
            'api-org-b',
            self.coach_b,
        )
        self.judo = Sport.objects.create(code='api-judo', name='Judo')
        self.organization_sport_a = OrganizationSport.objects.create(
            organization=self.organization_a,
            sport=self.judo,
            name='Judo A',
        )
        self.organization_sport_b = OrganizationSport.objects.create(
            organization=self.organization_b,
            sport=self.judo,
            name='Judo B',
        )
        self.branch_a = Branch.objects.create(
            organization=self.organization_a,
            name='Branch A',
        )
        self.branch_b = Branch.objects.create(
            organization=self.organization_b,
            name='Branch B',
        )
        self.create_profile_and_membership(
            self.coach_a,
            Profile.ROLE_COACH,
            self.organization_a,
            OrganizationMember.ROLE_COACH,
        )
        self.create_profile_and_membership(
            self.coach_b,
            Profile.ROLE_COACH,
            self.organization_b,
            OrganizationMember.ROLE_COACH,
        )
        OrganizationMember.objects.create(
            organization=self.organization_a,
            user=self.viewer_a,
            role=OrganizationMember.ROLE_VIEWER,
        )
        self.group_a = Group.objects.create(
            organization=self.organization_a,
            branch=self.branch_a,
            organization_sport=self.organization_sport_a,
            coach=self.coach_a,
            name='API Group A',
        )
        self.group_b = Group.objects.create(
            organization=self.organization_b,
            branch=self.branch_b,
            organization_sport=self.organization_sport_b,
            coach=self.coach_b,
            name='API Group B',
        )
        self.athlete_a = self.create_athlete(
            self.athlete_user_a,
            self.organization_a,
            self.group_a,
            'Athlete',
            'A',
        )
        self.athlete_b = self.create_athlete(
            None,
            self.organization_b,
            self.group_b,
            'Athlete',
            'B',
        )
        self.session_a = TrainingSession.objects.create(
            organization=self.organization_a,
            group=self.group_a,
            coach=self.coach_a,
            scheduled_at=timezone.now(),
            duration_minutes=60,
        )
        self.attendance_a = Attendance.objects.create(
            session=self.session_a,
            athlete=self.athlete_a,
            status=Attendance.STATUS_PRESENT,
            marked_by=self.coach_a,
            marked_at=timezone.now(),
        )
        self.point_rule_a = PointRule.objects.create(
            organization=self.organization_a,
            organization_sport=self.organization_sport_a,
            name='API Rule',
            points=10,
            category=PointRule.CATEGORY_TECHNIQUE,
            importance=PointRule.IMPORTANCE_MEDIUM,
        )
        self.point_event_a = PointEvent.objects.create(
            organization=self.organization_a,
            student=self.athlete_a,
            athlete=self.athlete_a,
            group=self.group_a,
            coach=self.coach_a,
            created_by=self.coach_a,
            points=10,
            category=PointRule.CATEGORY_TECHNIQUE,
            importance=PointRule.IMPORTANCE_MEDIUM,
            comment='API points',
        )
        self.achievement_a = Achievement.objects.create(
            organization=self.organization_a,
            organization_sport=self.organization_sport_a,
            sport=self.judo,
            title='API Achievement',
            importance=PointRule.IMPORTANCE_SMALL,
        )
        self.alert_a = ActivityAlert.objects.create(
            organization=self.organization_a,
            athlete=self.athlete_a,
            group=self.group_a,
            sport=self.judo,
            risk_level=ActivityAlert.RISK_MEDIUM,
            title='API Alert',
            explanation='API explanation',
        )

    def create_user(self, username):
        return User.objects.create_user(
            username=username,
            password='password123',
        )

    def create_organization(self, name, slug, owner):
        return Organization.objects.create(
            name=name,
            slug=slug,
            owner=owner,
        )

    def create_profile_and_membership(
        self,
        user,
        profile_role,
        organization,
        member_role,
    ):
        Profile.objects.create(
            user=user,
            role=profile_role,
            organization=organization,
        )
        OrganizationMember.objects.create(
            organization=organization,
            user=user,
            role=member_role,
        )

    def create_athlete(self, user, organization, group, first_name, last_name):
        if user is not None:
            self.create_profile_and_membership(
                user,
                Profile.ROLE_STUDENT,
                organization,
                OrganizationMember.ROLE_ATHLETE,
            )

        athlete = Student.objects.create(
            user=user,
            organization=organization,
            group=group,
            first_name=first_name,
            last_name=last_name,
            age=12,
            sport_level=Student.BELT_WHITE,
            sport_data={'sport_level': Student.BELT_WHITE},
        )
        AthleteGroupMembership.objects.create(
            athlete=athlete,
            group=group,
            is_active=True,
        )

        return athlete

    def org_query(self, organization=None):
        organization = organization or self.organization_a

        return {'organization': organization.slug}

    def test_organization_list_is_limited_to_memberships(self):
        self.client.force_authenticate(self.coach_a)

        response = self.client.get(reverse('api:organization-list'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        slugs = {item['slug'] for item in response.data['results']}
        self.assertEqual(slugs, {self.organization_a.slug})

    def test_group_list_is_filtered_by_current_organization(self):
        self.client.force_authenticate(self.coach_a)

        response = self.client.get(
            reverse('api:group-list'),
            self.org_query(),
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        names = {item['name'] for item in response.data['results']}
        self.assertEqual(names, {self.group_a.name})

    def test_foreign_group_detail_returns_404(self):
        self.client.force_authenticate(self.coach_a)

        response = self.client.get(
            reverse('api:group-detail', args=(self.group_b.id,)),
            self.org_query(),
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_cannot_create_group_with_foreign_branch(self):
        self.client.force_authenticate(self.coach_a)

        response = self.client.post(
            reverse('api:group-list'),
            {
                'organization': self.organization_b.id,
                'branch': self.branch_b.id,
                'organization_sport': self.organization_sport_a.id,
                'name': 'Invalid API Group',
            },
            format='json',
            QUERY_STRING=f'organization={self.organization_a.slug}',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Group.objects.filter(name='Invalid API Group').exists())

    def test_can_create_group_in_current_organization(self):
        self.client.force_authenticate(self.coach_a)

        response = self.client.post(
            reverse('api:group-list'),
            {
                'branch': self.branch_a.id,
                'organization_sport': self.organization_sport_a.id,
                'name': 'Valid API Group',
            },
            format='json',
            QUERY_STRING=f'organization={self.organization_a.slug}',
        )

        group = Group.objects.get(name='Valid API Group')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(group.organization, self.organization_a)
        self.assertEqual(group.coach, self.coach_a)

    def test_cannot_create_attendance_for_foreign_athlete(self):
        self.client.force_authenticate(self.coach_a)

        response = self.client.post(
            reverse('api:attendance-list'),
            {
                'session': self.session_a.id,
                'athlete': self.athlete_b.id,
                'status': Attendance.STATUS_PRESENT,
            },
            format='json',
            QUERY_STRING=f'organization={self.organization_a.slug}',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_viewer_cannot_modify_group(self):
        self.client.force_authenticate(self.viewer_a)

        response = self.client.patch(
            reverse('api:group-detail', args=(self.group_a.id,)),
            {'name': 'Viewer changed'},
            format='json',
            QUERY_STRING=f'organization={self.organization_a.slug}',
        )

        self.group_a.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.group_a.name, 'API Group A')

    def test_athlete_cannot_create_point_event(self):
        self.client.force_authenticate(self.athlete_user_a)

        response = self.client.post(
            reverse('api:point-event-list'),
            {
                'athlete': self.athlete_a.id,
                'point_rule': self.point_rule_a.id,
                'points': 10,
                'comment': 'Should not save',
            },
            format='json',
            QUERY_STRING=f'organization={self.organization_a.slug}',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_analytics_are_filtered_by_current_organization(self):
        self.client.force_authenticate(self.coach_a)

        response = self.client.get(
            reverse('api:analytics'),
            self.org_query(),
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['organization'], self.organization_a.slug)
        self.assertEqual(response.data['groups'], 1)
        self.assertEqual(response.data['athletes'], 1)
        self.assertEqual(response.data['points_total'], 10)

    def test_activity_alert_can_be_resolved_by_coach(self):
        self.client.force_authenticate(self.coach_a)

        response = self.client.patch(
            reverse('api:activity-alert-resolve', args=(self.alert_a.id,)),
            {'resolution_reason': 'Handled'},
            format='json',
            QUERY_STRING=f'organization={self.organization_a.slug}',
        )

        self.alert_a.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.alert_a.status, ActivityAlert.STATUS_RESOLVED)

    def test_openapi_schema_is_available(self):
        response = self.client.get(reverse('api:openapi-schema'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('/api/v1/groups/', response.data['paths'])
        self.assertIn('/api/v1/activity-alerts/', response.data['paths'])
