from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from organizations.models import (
    Branch,
    Organization,
    OrganizationMember,
    OrganizationSport,
    Sport,
)

from .forms import StudentAchievementForm
from .models import (
    Achievement,
    AthleteGroupMembership,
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
        self.judo = self.create_sport('judo', 'Дзюдо')
        self.organization_sport_a = self.create_organization_sport(
            self.organization_a,
            self.judo,
        )
        self.organization_sport_b = self.create_organization_sport(
            self.organization_b,
            self.judo,
        )
        self.branch_a = self.create_branch(self.organization_a, 'Branch A')
        self.branch_b = self.create_branch(self.organization_b, 'Branch B')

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
            branch=self.branch_a,
            organization_sport=self.organization_sport_a,
            coach=self.coach_a,
        )
        self.group_b = Group.objects.create(
            name='Group B',
            organization=self.organization_b,
            branch=self.branch_b,
            organization_sport=self.organization_sport_b,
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

    def create_sport(self, code, name):
        sport, created = Sport.objects.get_or_create(
            code=code,
            defaults={'name': name},
        )

        return sport

    def create_organization_sport(self, organization, sport):
        return OrganizationSport.objects.create(
            organization=organization,
            sport=sport,
            name=sport.name,
        )

    def create_branch(self, organization, name):
        return Branch.objects.create(
            organization=organization,
            name=name,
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

        student = Student.objects.create(
            user=user,
            group=group,
            organization=organization,
            first_name=first_name,
            last_name=last_name,
            age=12,
            belt=Student.BELT_WHITE,
            sport_data={'belt': Student.BELT_WHITE},
        )

        AthleteGroupMembership.objects.create(
            athlete=student,
            group=group,
            is_active=True,
        )

        return student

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


class DojoMultiSportCreationTests(TestCase):
    def setUp(self):
        self.coach = User.objects.create_user(
            username='sport-coach',
            password='password123',
        )
        self.organization = Organization.objects.create(
            name='Multisport Club',
            slug='multisport-club',
            owner=self.coach,
        )
        Profile.objects.create(
            user=self.coach,
            role=Profile.ROLE_COACH,
            organization=self.organization,
        )
        OrganizationMember.objects.create(
            organization=self.organization,
            user=self.coach,
            role=OrganizationMember.ROLE_OWNER,
        )
        self.branch = Branch.objects.create(
            organization=self.organization,
            name='Main branch',
        )
        self.organization_sports = {
            code: self.create_organization_sport(code, name)
            for code, name in (
                ('judo', 'Дзюдо'),
                ('swimming', 'Плавание'),
                ('gymnastics', 'Спортивная гимнастика'),
                ('football', 'Футбол'),
            )
        }
        self.client.force_login(self.coach)

    def create_organization_sport(self, code, name):
        sport, created = Sport.objects.get_or_create(
            code=code,
            defaults={'name': name},
        )

        return OrganizationSport.objects.create(
            organization=self.organization,
            sport=sport,
            name=name,
        )

    def org_url(self, name, *args):
        return reverse(
            f'dojo:{name}',
            args=(self.organization.slug, *args),
        )

    def create_group_via_view(self, sport_code):
        response = self.client.post(
            self.org_url('group_create'),
            {
                'name': f'{sport_code.title()} group',
                'branch': self.branch.id,
                'organization_sport': self.organization_sports[sport_code].id,
            },
        )

        self.assertEqual(response.status_code, 302)

        return Group.objects.get(name=f'{sport_code.title()} group')

    def create_student_via_view(self, group, username, extra_data):
        data = {
            'username': username,
            'password': 'password123',
            'first_name': username,
            'last_name': 'Athlete',
            'age': 12,
        }
        data.update(extra_data)

        response = self.client.post(
            self.org_url('student_create', group.id),
            data,
        )

        self.assertEqual(response.status_code, 302)

        return Student.objects.get(user__username=username)

    def test_create_judo_group_and_student_belt_data(self):
        group = self.create_group_via_view('judo')
        student = self.create_student_via_view(
            group,
            'judo-athlete',
            {'belt': Student.BELT_YELLOW},
        )

        self.assertEqual(group.organization_sport.sport.code, 'judo')
        self.assertEqual(student.belt, Student.BELT_YELLOW)
        self.assertEqual(student.sport_data, {'belt': Student.BELT_YELLOW})

    def test_create_swimming_group_and_student_data(self):
        group = self.create_group_via_view('swimming')
        student = self.create_student_via_view(
            group,
            'swimming-athlete',
            {
                'swimming_style': 'Кроль',
                'swimming_distance': 100,
                'swimming_time': '01:12.50',
            },
        )

        self.assertEqual(group.organization_sport.sport.code, 'swimming')
        self.assertEqual(
            student.sport_data,
            {
                'style': 'Кроль',
                'distance': 100,
                'time': '01:12.50',
            },
        )

    def test_create_gymnastics_group_and_student_data(self):
        group = self.create_group_via_view('gymnastics')
        student = self.create_student_via_view(
            group,
            'gymnastics-athlete',
            {
                'gymnastics_element': 'Фляк',
                'gymnastics_difficulty': 'B',
                'gymnastics_score': '9.50',
            },
        )

        self.assertEqual(group.organization_sport.sport.code, 'gymnastics')
        self.assertEqual(
            student.sport_data,
            {
                'element': 'Фляк',
                'difficulty': 'B',
                'score': '9.5',
            },
        )

    def test_create_football_group_and_student_data(self):
        group = self.create_group_via_view('football')
        student = self.create_student_via_view(
            group,
            'football-athlete',
            {
                'football_position': 'Нападающий',
                'football_goals': 7,
                'football_assists': 3,
                'football_minutes': 540,
            },
        )

        self.assertEqual(group.organization_sport.sport.code, 'football')
        self.assertEqual(
            student.sport_data,
            {
                'position': 'Нападающий',
                'goals': 7,
                'assists': 3,
                'minutes': 540,
            },
        )

    def test_athlete_can_be_active_member_of_multiple_groups(self):
        first_group = self.create_group_via_view('judo')
        second_group = self.create_group_via_view('football')
        student = self.create_student_via_view(
            first_group,
            'multi-group-athlete',
            {'belt': Student.BELT_WHITE},
        )

        AthleteGroupMembership.objects.create(
            athlete=student,
            group=second_group,
            is_active=True,
        )

        self.assertEqual(student.group_memberships.filter(is_active=True).count(), 2)
