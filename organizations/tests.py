from django.contrib.auth.models import AnonymousUser, User
from django.core import mail
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.http import HttpResponse
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.views import View

from activity_detection.models import ActivityAlert
from dojo.models import AthleteGroupMembership, Group, Profile, Student

from .mixins import OrganizationRoleRequiredMixin
from .models import (
    Branch,
    Invitation,
    Organization,
    OrganizationMember,
    OrganizationSport,
    OrganizationSubscription,
    Sport,
    SubscriptionPlan,
)
from .services import (
    accept_invitation,
    create_invitation,
    ensure_limit_available,
    get_limit_usage,
    get_organization_by_slug,
    switch_subscription_plan,
)


class OrganizationTestCase(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username='owner',
            password='password123',
        )
        self.member_user = User.objects.create_user(
            username='member',
            password='password123',
        )
        self.other_user = User.objects.create_user(
            username='other',
            password='password123',
        )
        self.organization = Organization.objects.create(
            name='Judo Club',
            slug='judo-club',
            owner=self.owner,
            contact_email='club@example.com',
        )

    def create_membership(self, user=None, role=OrganizationMember.ROLE_COACH):
        return OrganizationMember.objects.create(
            organization=self.organization,
            user=user or self.member_user,
            role=role,
            invited_by=self.owner,
        )


class OrganizationModelTests(OrganizationTestCase):
    def test_user_can_belong_to_multiple_organizations(self):
        second_organization = Organization.objects.create(
            name='Second Club',
            slug='second-club',
            owner=self.owner,
        )

        first_membership = self.create_membership(self.member_user)
        second_membership = OrganizationMember.objects.create(
            organization=second_organization,
            user=self.member_user,
            role=OrganizationMember.ROLE_VIEWER,
        )

        self.assertEqual(first_membership.user, self.member_user)
        self.assertEqual(second_membership.user, self.member_user)
        self.assertEqual(self.member_user.organization_memberships.count(), 2)

    def test_organization_and_user_pair_is_unique(self):
        self.create_membership(self.member_user)

        with self.assertRaises(IntegrityError):
            OrganizationMember.objects.create(
                organization=self.organization,
                user=self.member_user,
                role=OrganizationMember.ROLE_VIEWER,
            )

    def test_all_required_roles_are_available(self):
        role_values = {
            role for role, label in OrganizationMember.ROLE_CHOICES
        }

        self.assertEqual(
            role_values,
            {
                'owner',
                'admin',
                'coach',
                'assistant_coach',
                'athlete',
                'parent',
                'viewer',
            },
        )

    def test_member_has_role_accepts_single_role_and_role_list(self):
        membership = self.create_membership(
            self.member_user,
            OrganizationMember.ROLE_ASSISTANT_COACH,
        )

        self.assertTrue(
            membership.has_role(OrganizationMember.ROLE_ASSISTANT_COACH)
        )
        self.assertTrue(
            membership.has_role([
                OrganizationMember.ROLE_COACH,
                OrganizationMember.ROLE_ASSISTANT_COACH,
            ])
        )
        self.assertFalse(membership.has_role(OrganizationMember.ROLE_OWNER))


class OrganizationServiceTests(OrganizationTestCase):
    def test_get_organization_by_slug_returns_active_organization(self):
        organization = get_organization_by_slug('judo-club')

        self.assertEqual(organization, self.organization)

    def test_get_organization_by_slug_ignores_inactive_organization(self):
        self.organization.is_active = False
        self.organization.save(update_fields=['is_active'])

        response = self.client.get(
            reverse(
                'organizations:dashboard',
                kwargs={'organization_slug': self.organization.slug},
            )
        )

        self.assertEqual(response.status_code, 404)


class OrganizationMembershipViewTests(OrganizationTestCase):
    def test_member_can_open_organization_dashboard(self):
        self.create_membership(
            self.member_user,
            OrganizationMember.ROLE_COACH,
        )
        self.client.force_login(self.member_user)

        response = self.client.get(
            reverse(
                'organizations:dashboard',
                kwargs={'organization_slug': self.organization.slug},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Кабинет организации')
        self.assertEqual(response.context['organization'], self.organization)

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(
            reverse(
                'organizations:dashboard',
                kwargs={'organization_slug': self.organization.slug},
            )
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response['Location'])

    def test_non_member_cannot_open_organization_dashboard(self):
        self.client.force_login(self.other_user)

        response = self.client.get(
            reverse(
                'organizations:dashboard',
                kwargs={'organization_slug': self.organization.slug},
            )
        )

        self.assertEqual(response.status_code, 403)

    def test_inactive_member_cannot_open_organization_dashboard(self):
        OrganizationMember.objects.create(
            organization=self.organization,
            user=self.member_user,
            role=OrganizationMember.ROLE_VIEWER,
            is_active=False,
        )
        self.client.force_login(self.member_user)

        response = self.client.get(
            reverse(
                'organizations:dashboard',
                kwargs={'organization_slug': self.organization.slug},
            )
        )

        self.assertEqual(response.status_code, 403)

    def test_attention_page_is_tenant_scoped(self):
        self.create_membership(
            self.member_user,
            OrganizationMember.ROLE_COACH,
        )
        other_organization = Organization.objects.create(
            name='Other Club',
            slug='other-club',
            owner=self.owner,
        )
        sport = Sport.objects.create(code='test-judo', name='Judo')
        organization_sport = OrganizationSport.objects.create(
            organization=self.organization,
            sport=sport,
            name='Judo',
        )
        other_sport = OrganizationSport.objects.create(
            organization=other_organization,
            sport=sport,
            name='Other Judo',
        )
        branch = Branch.objects.create(
            organization=self.organization,
            name='Main',
        )
        other_branch = Branch.objects.create(
            organization=other_organization,
            name='Other',
        )
        group = Group.objects.create(
            organization=self.organization,
            branch=branch,
            organization_sport=organization_sport,
            coach=self.member_user,
            name='Visible Group',
        )
        other_group = Group.objects.create(
            organization=other_organization,
            branch=other_branch,
            organization_sport=other_sport,
            coach=self.owner,
            name='Hidden Group',
        )
        athlete = Student.objects.create(
            organization=self.organization,
            group=group,
            first_name='Visible',
            last_name='Athlete',
            age=12,
        )
        hidden_athlete = Student.objects.create(
            organization=other_organization,
            group=other_group,
            first_name='Hidden',
            last_name='Athlete',
            age=12,
        )
        ActivityAlert.objects.create(
            organization=self.organization,
            athlete=athlete,
            group=group,
            sport=sport,
            risk_level=ActivityAlert.RISK_HIGH,
            title='Visible risk',
            explanation='Visible explanation',
        )
        ActivityAlert.objects.create(
            organization=other_organization,
            athlete=hidden_athlete,
            group=other_group,
            sport=sport,
            risk_level=ActivityAlert.RISK_HIGH,
            title='Hidden risk',
            explanation='Hidden explanation',
        )
        self.client.force_login(self.member_user)

        response = self.client.get(
            reverse(
                'organizations:attention_required',
                kwargs={'organization_slug': self.organization.slug},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Visible')
        self.assertNotContains(response, 'Hidden')

    def test_parent_dashboard_handles_empty_linked_children(self):
        OrganizationMember.objects.create(
            organization=self.organization,
            user=self.member_user,
            role=OrganizationMember.ROLE_PARENT,
        )
        self.client.force_login(self.member_user)

        response = self.client.get(
            reverse(
                'organizations:parent_dashboard',
                kwargs={'organization_slug': self.organization.slug},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Связанные дети пока не добавлены')


class OwnerOnlyView(OrganizationRoleRequiredMixin, View):
    allowed_organization_roles = (OrganizationMember.ROLE_OWNER,)

    def get(self, request, *args, **kwargs):
        return HttpResponse('ok')


class OrganizationRoleMixinTests(OrganizationTestCase):
    def setUp(self):
        super().setUp()
        self.factory = RequestFactory()

    def get_response_for_user(self, user):
        request = self.factory.get(
            f'/org/{self.organization.slug}/',
            HTTP_HOST='localhost',
        )
        request.user = user

        return OwnerOnlyView.as_view()(
            request,
            organization_slug=self.organization.slug,
        )

    def test_user_with_allowed_role_can_access_view(self):
        OrganizationMember.objects.create(
            organization=self.organization,
            user=self.owner,
            role=OrganizationMember.ROLE_OWNER,
        )

        response = self.get_response_for_user(self.owner)

        self.assertEqual(response.status_code, 200)

    def test_user_without_allowed_role_gets_permission_denied(self):
        self.create_membership(self.member_user, OrganizationMember.ROLE_COACH)

        with self.assertRaises(PermissionDenied):
            self.get_response_for_user(self.member_user)

    def test_anonymous_user_is_not_treated_as_member(self):
        response = self.get_response_for_user(AnonymousUser())

        self.assertEqual(response.status_code, 302)


class OrganizationSaaSTests(OrganizationTestCase):
    def setUp(self):
        super().setUp()
        self.owner.email = 'owner@example.com'
        self.owner.save(update_fields=['email'])
        OrganizationMember.objects.create(
            organization=self.organization,
            user=self.owner,
            role=OrganizationMember.ROLE_OWNER,
        )
        self.judo, created = Sport.objects.get_or_create(
            code='judo',
            defaults={'name': 'Дзюдо'},
        )
        self.organization_sport, created = OrganizationSport.objects.get_or_create(
            organization=self.organization,
            sport=self.judo,
            defaults={'name': 'Дзюдо'},
        )
        self.branch = Branch.objects.create(
            organization=self.organization,
            name='Main',
        )
        self.group = Group.objects.create(
            organization=self.organization,
            branch=self.branch,
            organization_sport=self.organization_sport,
            coach=self.owner,
            name='Main group',
        )

    def create_athlete(self, index):
        user = User.objects.create_user(
            username=f'athlete-{index}',
            password='password123',
        )
        Profile.objects.create(
            user=user,
            role=Profile.ROLE_STUDENT,
            organization=self.organization,
        )
        OrganizationMember.objects.create(
            organization=self.organization,
            user=user,
            role=OrganizationMember.ROLE_ATHLETE,
        )
        student = Student.objects.create(
            user=user,
            group=self.group,
            organization=self.organization,
            first_name='Athlete',
            last_name=str(index),
            age=12,
            sport_level=Student.BELT_WHITE,
            sport_data={'sport_level': Student.BELT_WHITE},
        )
        AthleteGroupMembership.objects.create(
            athlete=student,
            group=self.group,
            is_active=True,
        )

        return student

    def test_seeded_free_plan_limits_are_available(self):
        usage = get_limit_usage(self.organization)

        self.assertEqual(usage['plan'].code, SubscriptionPlan.CODE_FREE)
        self.assertEqual(usage['sports']['limit'], 1)
        self.assertEqual(usage['coaches']['limit'], 1)
        self.assertEqual(usage['athletes']['limit'], 30)

    def test_free_plan_rejects_athletes_over_limit(self):
        for index in range(30):
            self.create_athlete(index)

        with self.assertRaises(ValidationError):
            ensure_limit_available(self.organization, 'athletes')

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend'
    )
    def test_invitation_has_unique_token_and_sends_email(self):
        coach_plan = SubscriptionPlan.objects.get(code=SubscriptionPlan.CODE_COACH)
        switch_subscription_plan(self.organization, coach_plan)

        invitation = create_invitation(
            organization=self.organization,
            email='coach@example.com',
            role=OrganizationMember.ROLE_COACH,
            invited_by=self.owner,
        )

        self.assertTrue(invitation.token)
        self.assertEqual(Invitation.objects.filter(token=invitation.token).count(), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(invitation.token, mail.outbox[0].body)

    def test_free_plan_rejects_coach_invitation_over_limit(self):
        with self.assertRaises(ValidationError):
            create_invitation(
                organization=self.organization,
                email='coach@example.com',
                role=OrganizationMember.ROLE_COACH,
                invited_by=self.owner,
            )

    def test_accept_invitation_creates_membership(self):
        invited_user = User.objects.create_user(
            username='invited-athlete',
            email='athlete@example.com',
            password='password123',
        )
        invitation = Invitation.objects.create(
            organization=self.organization,
            email='athlete@example.com',
            role=OrganizationMember.ROLE_ATHLETE,
            invited_by=self.owner,
            expires_at=timezone.now() + timezone.timedelta(days=7),
        )

        accept_invitation(invitation, invited_user)

        invitation.refresh_from_db()
        self.assertEqual(invitation.status, Invitation.STATUS_ACCEPTED)
        self.assertIsNotNone(invitation.accepted_at)
        self.assertTrue(
            OrganizationMember.objects.filter(
                organization=self.organization,
                user=invited_user,
                role=OrganizationMember.ROLE_ATHLETE,
                is_active=True,
            ).exists()
        )

    def test_public_invitation_accept_view_requires_login_then_accepts(self):
        invited_user = User.objects.create_user(
            username='view-invited',
            email='view-invited@example.com',
            password='password123',
        )
        invitation = Invitation.objects.create(
            organization=self.organization,
            email='view-invited@example.com',
            role=OrganizationMember.ROLE_VIEWER,
            invited_by=self.owner,
            expires_at=timezone.now() + timezone.timedelta(days=7),
        )
        url = reverse(
            'organization_invitation_accept',
            kwargs={'token': invitation.token},
        )

        anonymous_response = self.client.get(url)
        self.assertEqual(anonymous_response.status_code, 302)
        self.assertIn('/login/', anonymous_response['Location'])

        self.client.force_login(invited_user)
        response = self.client.get(url)

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            OrganizationMember.objects.filter(
                organization=self.organization,
                user=invited_user,
                role=OrganizationMember.ROLE_VIEWER,
            ).exists()
        )

    def test_admin_can_open_and_switch_subscription_plan(self):
        self.client.force_login(self.owner)
        detail_response = self.client.get(
            reverse(
                'organizations:subscription_detail',
                kwargs={'organization_slug': self.organization.slug},
            )
        )

        club_plan = SubscriptionPlan.objects.get(code=SubscriptionPlan.CODE_CLUB)
        switch_response = self.client.post(
            reverse(
                'organizations:subscription_switch',
                kwargs={'organization_slug': self.organization.slug},
            ),
            {'plan': club_plan.id},
        )

        subscription = OrganizationSubscription.objects.get(
            organization=self.organization,
        )
        self.assertEqual(detail_response.status_code, 200)
        self.assertEqual(switch_response.status_code, 302)
        self.assertEqual(subscription.plan, club_plan)
        self.assertEqual(subscription.status, OrganizationSubscription.STATUS_ACTIVE)
