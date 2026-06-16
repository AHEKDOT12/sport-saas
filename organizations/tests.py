from django.contrib.auth.models import AnonymousUser, User
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from django.http import HttpResponse
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.views import View

from .mixins import OrganizationRoleRequiredMixin
from .models import Organization, OrganizationMember
from .services import get_organization_by_slug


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
