from django.contrib.admin.sites import AdminSite
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from organizations.models import (
    AuditLog,
    Branch,
    Organization,
    OrganizationMember,
    OrganizationSport,
    Sport,
)

from .forms import StudentAchievementForm
from .admin import (
    AthleteGroupMembershipAdmin,
    GroupAdmin,
    StudentAdmin,
    archive_selected_athlete_group_memberships,
    archive_selected_groups,
    archive_selected_students,
)
from .models import (
    Achievement,
    Attendance,
    AthleteGroupMembership,
    Group,
    PointEvent,
    PointRule,
    Profile,
    Student,
    StudentAchievement,
    TrainingSession,
)
from .services import (
    get_group_attendance_summary,
    get_group_rating,
    get_rank_info,
    recalculate_student_points,
    save_session_attendance,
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
            sport_level=Student.BELT_WHITE,
            sport_data={'sport_level': Student.BELT_WHITE},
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

    def test_student_delete_archives_student_and_user(self):
        self.login_coach_a()

        response = self.client.post(
            self.org_a_url('student_delete', self.student_a.id)
        )

        self.student_a.refresh_from_db()
        self.student_user_a.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.student_a.status, Student.STATUS_ARCHIVED)
        self.assertFalse(self.student_user_a.is_active)
        self.assertTrue(
            AuditLog.objects.filter(
                organization=self.organization_a,
                event=AuditLog.EVENT_ATHLETE_ARCHIVED,
                target_id=str(self.student_a.id),
            ).exists()
        )

    def test_group_delete_archives_group(self):
        self.login_coach_a()

        response = self.client.post(
            self.org_a_url('group_delete', self.group_a.id)
        )

        self.group_a.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertFalse(self.group_a.is_active)
        self.assertTrue(
            AuditLog.objects.filter(
                organization=self.organization_a,
                event=AuditLog.EVENT_GROUP_ARCHIVED,
                target_id=str(self.group_a.id),
            ).exists()
        )

    def test_admin_archive_actions_disable_physical_delete(self):
        request = RequestFactory().post('/admin/')
        request.user = self.coach_a
        admin_site = AdminSite()

        self.assertFalse(
            GroupAdmin(Group, admin_site).has_delete_permission(request)
        )
        self.assertFalse(
            StudentAdmin(Student, admin_site).has_delete_permission(request)
        )
        self.assertFalse(
            AthleteGroupMembershipAdmin(
                AthleteGroupMembership,
                admin_site,
            ).has_delete_permission(request)
        )

    def test_admin_archive_actions_mark_dojo_records_inactive(self):
        request = RequestFactory().post('/admin/')
        request.user = self.coach_a
        membership = self.student_a.group_memberships.get(group=self.group_a)

        archive_selected_athlete_group_memberships(
            None,
            request,
            AthleteGroupMembership.objects.filter(pk=membership.pk),
        )
        archive_selected_groups(
            None,
            request,
            Group.objects.filter(pk=self.group_a.pk),
        )
        archive_selected_students(
            None,
            request,
            Student.objects.filter(pk=self.student_a.pk),
        )

        membership.refresh_from_db()
        self.group_a.refresh_from_db()
        self.student_a.refresh_from_db()
        self.student_user_a.refresh_from_db()
        self.assertFalse(membership.is_active)
        self.assertFalse(self.group_a.is_active)
        self.assertEqual(self.student_a.status, Student.STATUS_ARCHIVED)
        self.assertFalse(self.student_user_a.is_active)
        self.assertTrue(
            AuditLog.objects.filter(
                organization=self.organization_a,
                event=AuditLog.EVENT_MEMBERSHIP_ARCHIVED,
            ).exists()
        )
        self.assertTrue(
            AuditLog.objects.filter(
                organization=self.organization_a,
                event=AuditLog.EVENT_GROUP_ARCHIVED,
            ).exists()
        )
        self.assertTrue(
            AuditLog.objects.filter(
                organization=self.organization_a,
                event=AuditLog.EVENT_ATHLETE_ARCHIVED,
            ).exists()
        )

    def test_csrf_required_for_mutating_coach_view(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.coach_a)

        response = csrf_client.post(
            self.org_a_url('group_delete', self.group_a.id)
        )

        self.group_a.refresh_from_db()
        self.assertEqual(response.status_code, 403)
        self.assertTrue(self.group_a.is_active)

    def test_athlete_cannot_use_coach_mutation_view(self):
        self.client.force_login(self.student_user_a)

        response = self.client.post(
            self.org_a_url('group_delete', self.group_a.id)
        )

        self.group_a.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.group_a.is_active)

    def test_point_event_delete_creates_audit_log(self):
        self.login_coach_a()

        response = self.client.post(
            self.org_a_url('point_event_delete', self.point_event_a.id)
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            AuditLog.objects.filter(
                organization=self.organization_a,
                event=AuditLog.EVENT_POINTS_CANCELLED,
                target_id=str(self.point_event_a.id),
            ).exists()
        )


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
                'is_active': 'on',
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
        self.assertEqual(student.sport_level, Student.BELT_YELLOW)
        self.assertEqual(student.sport_data, {'sport_level': Student.BELT_YELLOW})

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
        self.assertEqual(student.sport_level, '')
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


class DojoTrainingSessionAttendanceTests(TestCase):
    def setUp(self):
        self.coach_a = self.create_user('attendance-coach-a')
        self.coach_b = self.create_user('attendance-coach-b')
        self.coach_without_group = self.create_user('attendance-free-coach')
        self.student_user_a = self.create_user('attendance-student-a')
        self.student_user_b = self.create_user('attendance-student-b')

        self.organization_a = self.create_organization(
            'Attendance A',
            'attendance-a',
            self.coach_a,
        )
        self.organization_b = self.create_organization(
            'Attendance B',
            'attendance-b',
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
        self.branch_a = Branch.objects.create(
            organization=self.organization_a,
            name='Branch A',
        )
        self.branch_b = Branch.objects.create(
            organization=self.organization_b,
            name='Branch B',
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
        self.create_profile(
            self.coach_without_group,
            Profile.ROLE_COACH,
            self.organization_a,
            OrganizationMember.ROLE_COACH,
        )

        self.group_a = Group.objects.create(
            name='Attendance Group A',
            organization=self.organization_a,
            branch=self.branch_a,
            organization_sport=self.organization_sport_a,
            coach=self.coach_a,
        )
        self.group_b = Group.objects.create(
            name='Attendance Group B',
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
        self.second_student_a = Student.objects.create(
            group=self.group_a,
            organization=self.organization_a,
            first_name='Second',
            last_name='A',
            age=13,
            belt=Student.BELT_WHITE,
            sport_level=Student.BELT_WHITE,
            sport_data={'sport_level': Student.BELT_WHITE},
        )
        AthleteGroupMembership.objects.create(
            athlete=self.second_student_a,
            group=self.group_a,
            is_active=True,
        )
        self.student_b = self.create_student(
            self.student_user_b,
            self.organization_b,
            self.group_b,
            'Student',
            'B',
        )
        self.session_a = TrainingSession.objects.create(
            organization=self.organization_a,
            group=self.group_a,
            coach=self.coach_a,
            scheduled_at=timezone.now(),
            duration_minutes=60,
            topic='Ukemi',
            status=TrainingSession.STATUS_COMPLETED,
        )
        self.session_b = TrainingSession.objects.create(
            organization=self.organization_b,
            group=self.group_b,
            coach=self.coach_b,
            scheduled_at=timezone.now(),
            duration_minutes=60,
            topic='Foreign',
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
            sport_level=Student.BELT_WHITE,
            sport_data={'sport_level': Student.BELT_WHITE},
        )
        AthleteGroupMembership.objects.create(
            athlete=student,
            group=group,
            is_active=True,
        )

        return student

    def org_a_url(self, name, *args):
        return reverse(
            f'dojo:{name}',
            args=(self.organization_a.slug, *args),
        )

    def session_form_data(self, group):
        return {
            'group': group.id,
            'scheduled_at': timezone.now().strftime('%Y-%m-%dT%H:%M'),
            'duration_minutes': 75,
            'topic': 'Newaza',
            'notes': 'Focus on escapes',
            'status': TrainingSession.STATUS_SCHEDULED,
        }

    def test_coach_can_create_training_session_for_own_group(self):
        self.client.force_login(self.coach_a)

        response = self.client.post(
            self.org_a_url('training_session_create', self.group_a.id),
            self.session_form_data(self.group_a),
        )

        self.assertEqual(response.status_code, 302)
        session = TrainingSession.objects.get(topic='Newaza')
        self.assertEqual(session.organization, self.organization_a)
        self.assertEqual(session.group, self.group_a)
        self.assertEqual(session.coach, self.coach_a)

    def test_coach_without_group_access_cannot_create_session_for_group(self):
        self.client.force_login(self.coach_without_group)

        response = self.client.post(
            self.org_a_url('training_session_create', self.group_a.id),
            self.session_form_data(self.group_a),
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(TrainingSession.objects.filter(topic='Newaza').exists())

    def test_coach_cannot_access_foreign_training_session(self):
        self.client.force_login(self.coach_a)

        detail_response = self.client.get(
            self.org_a_url('training_session_detail', self.session_b.id)
        )
        edit_response = self.client.post(
            self.org_a_url('training_session_edit', self.session_b.id),
            self.session_form_data(self.group_a),
        )
        cancel_response = self.client.post(
            self.org_a_url('training_session_cancel', self.session_b.id)
        )
        attendance_response = self.client.post(
            self.org_a_url('training_session_attendance', self.session_b.id)
        )

        self.session_b.refresh_from_db()
        self.assertEqual(detail_response.status_code, 404)
        self.assertEqual(edit_response.status_code, 404)
        self.assertEqual(cancel_response.status_code, 404)
        self.assertEqual(attendance_response.status_code, 404)
        self.assertEqual(self.session_b.status, TrainingSession.STATUS_SCHEDULED)

    def test_bulk_attendance_marks_only_group_members_transactionally(self):
        self.client.force_login(self.coach_a)

        response = self.client.post(
            self.org_a_url('training_session_attendance', self.session_a.id),
            {
                f'status_{self.student_a.id}': Attendance.STATUS_PRESENT,
                f'comment_{self.student_a.id}': 'On time',
                f'status_{self.second_student_a.id}': Attendance.STATUS_LATE,
                f'comment_{self.second_student_a.id}': 'Traffic',
                f'status_{self.student_b.id}': Attendance.STATUS_ABSENT,
                f'comment_{self.student_b.id}': 'Injected foreign athlete',
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            Attendance.objects.filter(session=self.session_a).count(),
            2,
        )
        self.assertFalse(
            Attendance.objects.filter(
                session=self.session_a,
                athlete=self.student_b,
            ).exists()
        )
        self.assertTrue(
            Attendance.objects.filter(
                session=self.session_a,
                athlete=self.student_a,
                status=Attendance.STATUS_PRESENT,
                marked_by=self.coach_a,
            ).exists()
        )
        self.assertTrue(
            AuditLog.objects.filter(
                organization=self.organization_a,
                event=AuditLog.EVENT_ATTENDANCE_CHANGED,
            ).exists()
        )

    def test_service_rejects_attendance_for_athlete_outside_session_group(self):
        with self.assertRaises(PermissionDenied):
            save_session_attendance(
                self.session_a,
                self.coach_a,
                [
                    {
                        'athlete': self.student_b,
                        'status': Attendance.STATUS_PRESENT,
                        'comment': '',
                    },
                ],
            )

        self.assertFalse(
            Attendance.objects.filter(
                session=self.session_a,
                athlete=self.student_b,
            ).exists()
        )

    def test_attendance_summary_ignores_excused_and_exempt_as_unexplained(self):
        third_student = Student.objects.create(
            group=self.group_a,
            organization=self.organization_a,
            first_name='Third',
            last_name='A',
            age=14,
            belt=Student.BELT_WHITE,
            sport_level=Student.BELT_WHITE,
            sport_data={'sport_level': Student.BELT_WHITE},
        )
        fourth_student = Student.objects.create(
            group=self.group_a,
            organization=self.organization_a,
            first_name='Fourth',
            last_name='A',
            age=15,
            belt=Student.BELT_WHITE,
            sport_level=Student.BELT_WHITE,
            sport_data={'sport_level': Student.BELT_WHITE},
        )
        for student in (third_student, fourth_student):
            AthleteGroupMembership.objects.create(
                athlete=student,
                group=self.group_a,
                is_active=True,
            )

        Attendance.objects.create(
            session=self.session_a,
            athlete=self.student_a,
            status=Attendance.STATUS_PRESENT,
            marked_by=self.coach_a,
            marked_at=timezone.now(),
        )
        Attendance.objects.create(
            session=self.session_a,
            athlete=self.second_student_a,
            status=Attendance.STATUS_ABSENT,
            marked_by=self.coach_a,
            marked_at=timezone.now(),
        )
        Attendance.objects.create(
            session=self.session_a,
            athlete=third_student,
            status=Attendance.STATUS_EXCUSED,
            marked_by=self.coach_a,
            marked_at=timezone.now(),
        )
        Attendance.objects.create(
            session=self.session_a,
            athlete=fourth_student,
            status=Attendance.STATUS_EXEMPT,
            marked_by=self.coach_a,
            marked_at=timezone.now(),
        )

        summary = get_group_attendance_summary(self.group_a)

        self.assertEqual(summary['unexplained_absences'], 1)
        self.assertEqual(summary['considered_count'], 2)
        self.assertEqual(summary['attendance_percent'], 50)


class DojoGameMechanicsTests(TestCase):
    def setUp(self):
        self.coach = User.objects.create_user(
            username='game-coach',
            password='password123',
        )
        self.organization = Organization.objects.create(
            name='Game Club',
            slug='game-club',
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
        self.judo, created = Sport.objects.get_or_create(
            code='judo',
            defaults={'name': 'Дзюдо'},
        )
        self.organization_sport = OrganizationSport.objects.create(
            organization=self.organization,
            sport=self.judo,
            name='Дзюдо',
        )
        self.branch = Branch.objects.create(
            organization=self.organization,
            name='Main',
        )
        self.group = Group.objects.create(
            name='Game Group',
            organization=self.organization,
            branch=self.branch,
            organization_sport=self.organization_sport,
            coach=self.coach,
        )
        self.student = self.create_student(
            'game-athlete',
            'Game',
            'Athlete',
            Student.BELT_BLACK,
        )
        self.second_student = self.create_student(
            'game-athlete-second',
            'Second',
            'Athlete',
            Student.BELT_WHITE,
        )
        self.client.force_login(self.coach)

    def create_student(self, username, first_name, last_name, sport_level):
        user = User.objects.create_user(
            username=username,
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
            first_name=first_name,
            last_name=last_name,
            age=12,
            belt=sport_level,
            sport_level=sport_level,
            sport_data={'sport_level': sport_level},
        )
        AthleteGroupMembership.objects.create(
            athlete=student,
            group=self.group,
            is_active=True,
        )

        return student

    def org_url(self, name, *args):
        return reverse(
            f'dojo:{name}',
            args=(self.organization.slug, *args),
        )

    def test_point_rule_overrides_points_and_updates_rating(self):
        rule = PointRule.objects.create(
            organization=self.organization,
            organization_sport=self.organization_sport,
            sport=self.judo,
            name='Clean throw',
            points=75,
            category=PointRule.CATEGORY_TECHNIQUE,
            importance=PointRule.IMPORTANCE_MAJOR,
            is_active=True,
        )

        response = self.client.post(
            self.org_url('point_event_create', self.student.id),
            {
                'point_rule': rule.id,
                'training_session': '',
                'points': 5,
                'category': PointRule.CATEGORY_OTHER,
                'importance': PointRule.IMPORTANCE_SMALL,
                'comment': 'Rule should win',
            },
        )

        self.assertEqual(response.status_code, 302)
        event = PointEvent.objects.get(athlete=self.student)
        self.assertEqual(event.points, 75)
        self.assertEqual(event.category, PointRule.CATEGORY_TECHNIQUE)
        self.assertEqual(event.importance, PointRule.IMPORTANCE_MAJOR)
        self.assertEqual(event.created_by, self.coach)
        self.assertEqual(event.group, self.group)
        self.assertTrue(
            AuditLog.objects.filter(
                organization=self.organization,
                event=AuditLog.EVENT_POINTS_AWARDED,
                target_id=str(event.id),
            ).exists()
        )
        self.student.refresh_from_db()
        self.assertEqual(self.student.total_points, 75)

        self.second_student.total_points = 20
        self.second_student.save(update_fields=['total_points'])
        rating = list(get_group_rating(self.group))

        self.assertEqual(rating[0], self.student)

    def test_platform_rank_is_separate_from_real_sport_level(self):
        PointEvent.objects.create(
            organization=self.organization,
            student=self.student,
            athlete=self.student,
            group=self.group,
            coach=self.coach,
            created_by=self.coach,
            points=250,
            category=PointRule.CATEGORY_EXAM,
            importance=PointRule.IMPORTANCE_MAJOR,
            comment='Platform points',
        )

        recalculate_student_points(self.student)
        self.student.refresh_from_db()
        rank_info = get_rank_info(self.student.total_points)

        self.assertEqual(self.student.sport_level, Student.BELT_BLACK)
        self.assertEqual(rank_info['name'], 'Серебро')

    def test_global_sport_achievement_is_awarded_with_coach_comment(self):
        achievement = Achievement.objects.create(
            organization=None,
            sport=self.judo,
            title='Judo milestone',
            description='Global judo template',
            importance=PointRule.IMPORTANCE_MAJOR,
        )

        response = self.client.post(
            self.org_url('student_achievement_create', self.student.id),
            {
                'achievement': achievement.id,
                'coach_comment': 'Strong progress',
            },
        )

        self.assertEqual(response.status_code, 302)
        awarded = StudentAchievement.objects.get(
            student=self.student,
            achievement=achievement,
        )
        self.assertEqual(awarded.organization, self.organization)
        self.assertEqual(awarded.importance, PointRule.IMPORTANCE_MAJOR)
        self.assertEqual(awarded.coach_comment, 'Strong progress')
        self.assertTrue(
            AuditLog.objects.filter(
                organization=self.organization,
                event=AuditLog.EVENT_ACHIEVEMENT_AWARDED,
                target_id=str(awarded.id),
            ).exists()
        )
