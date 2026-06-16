from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from organizations.models import Organization, OrganizationMember

from .forms import StudentAchievementForm
from .models import (
    Achievement,
    Group,
    PointEvent,
    Profile,
    Student,
    StudentAchievement,
)


class DojoTenantAccessTests(TestCase):
    def setUp(self):
        self.coach_a = self.create_user('coach-a')
        self.coach_b = self.create_user('coach-b')
        self.student_user_a = self.create_user('student-a')
        self.student_user_b = self.create_user('student-b')

        self.organization_a = self.create_organization(
            'Organization A',
            'org-a',
            self.coach_a,
        )
        self.organization_b = self.create_organization(
            'Organization B',
            'org-b',
            self.coach_b,
        )

        self.create_profile(
            self.coach_a,
            Profile.ROLE_COACH,
            self.organization_a,
            OrganizationMember.ROLE_OWNER,
        )
        self.create_profile(
            self.coach_b,
            Profile.ROLE_COACH,
            self.organization_b,
            OrganizationMember.ROLE_OWNER,
        )

        self.group_a = Group.objects.create(
            name='Group A',
            organization=self.organization_a,
            coach=self.coach_a,
        )
        self.group_b = Group.objects.create(
            name='Group B',
            organization=self.organization_b,
            coach=self.coach_b,
        )

        self.student_a = self.create_student(
            self.student_user_a,
            self.organization_a,
            self.group_a,
            'Student',
            'A',
        )
        self.student_b = self.create_student(
            self.student_user_b,
            self.organization_b,
            self.group_b,
            'Student',
            'B',
        )

        self.point_event_a = PointEvent.objects.create(
            organization=self.organization_a,
            student=self.student_a,
            coach=self.coach_a,
            points=10,
            comment='Own event',
        )
        self.point_event_b = PointEvent.objects.create(
            organization=self.organization_b,
            student=self.student_b,
            coach=self.coach_b,
            points=20,
            comment='Foreign event',
        )

        self.achievement_a = Achievement.objects.create(
            organization=self.organization_a,
            title='Own achievement',
            icon='A',
        )
        self.achievement_b = Achievement.objects.create(
            organization=self.organization_b,
            title='Foreign achievement',
            icon='B',
        )
        self.student_achievement_b = StudentAchievement.objects.create(
            organization=self.organization_b,
            student=self.student_b,
            achievement=self.achievement_b,
            awarded_by=self.coach_b,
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

    def create_profile(self, user, profile_role, organization, member_role):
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

    def create_student(self, user, organization, group, first_name, last_name):
        self.create_profile(
            user,
            Profile.ROLE_STUDENT,
            organization,
            OrganizationMember.ROLE_ATHLETE,
        )

        return Student.objects.create(
            user=user,
            group=group,
            organization=organization,
            first_name=first_name,
            last_name=last_name,
            age=12,
            belt=Student.BELT_WHITE,
        )

    def login_coach_a(self):
        self.client.force_login(self.coach_a)

    def org_a_url(self, name, *args):
        return reverse(
            f'dojo:{name}',
            args=(self.organization_a.slug, *args),
        )

    def test_coach_can_view_own_group(self):
        self.login_coach_a()

        response = self.client.get(
            self.org_a_url('coach_group_detail', self.group_a.id)
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.group_a.name)

    def test_coach_cannot_view_student_from_another_organization(self):
        self.login_coach_a()

        response = self.client.get(
            self.org_a_url('coach_student_detail', self.student_b.id)
        )

        self.assertEqual(response.status_code, 404)

    def test_coach_cannot_edit_student_from_another_organization(self):
        self.login_coach_a()

        get_response = self.client.get(
            self.org_a_url('student_edit', self.student_b.id)
        )
        post_response = self.client.post(
            self.org_a_url('student_edit', self.student_b.id),
            {
                'first_name': 'Changed',
                'last_name': 'Name',
                'age': 13,
                'belt': Student.BELT_YELLOW,
            },
        )

        self.student_b.refresh_from_db()
        self.assertEqual(get_response.status_code, 404)
        self.assertEqual(post_response.status_code, 404)
        self.assertEqual(self.student_b.first_name, 'Student')

    def test_coach_cannot_delete_group_from_another_organization(self):
        self.login_coach_a()

        get_response = self.client.get(
            self.org_a_url('group_delete', self.group_b.id)
        )
        post_response = self.client.post(
            self.org_a_url('group_delete', self.group_b.id)
        )

        self.assertEqual(get_response.status_code, 404)
        self.assertEqual(post_response.status_code, 404)
        self.assertTrue(Group.objects.filter(id=self.group_b.id).exists())

    def test_coach_cannot_edit_foreign_point_event_by_id(self):
        self.login_coach_a()

        response = self.client.post(
            self.org_a_url('point_event_edit', self.point_event_b.id),
            {
                'points': 99,
                'comment': 'Should not save',
            },
        )

        self.point_event_b.refresh_from_db()
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.point_event_b.points, 20)

    def test_coach_cannot_delete_foreign_student_achievement_by_id(self):
        self.login_coach_a()

        response = self.client.post(
            self.org_a_url(
                'student_achievement_delete',
                self.student_achievement_b.id,
            )
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            StudentAchievement.objects.filter(
                id=self.student_achievement_b.id,
            ).exists()
        )

    def test_foreign_achievement_choice_is_rejected_in_form(self):
        form = StudentAchievementForm(
            data={'achievement': self.achievement_b.id},
            student=self.student_a,
            organization=self.organization_a,
        )

        self.assertFalse(form.is_valid())
        self.assertIn('achievement', form.errors)

    def test_foreign_achievement_id_is_not_awarded_from_view(self):
        self.login_coach_a()

        response = self.client.post(
            self.org_a_url(
                'student_achievement_create',
                self.student_a.id,
            ),
            {'achievement': self.achievement_b.id},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            StudentAchievement.objects.filter(
                student=self.student_a,
                achievement=self.achievement_b,
            ).exists()
        )

    def test_user_from_another_organization_cannot_use_org_a_slug(self):
        self.client.force_login(self.coach_b)

        response = self.client.get(
            self.org_a_url('coach_student_detail', self.student_b.id)
        )

        self.assertEqual(response.status_code, 404)
