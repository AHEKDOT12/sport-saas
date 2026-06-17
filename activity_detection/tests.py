from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from dojo.models import (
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
from organizations.models import (
    Branch,
    Organization,
    OrganizationMember,
    OrganizationSport,
    Sport,
)

from .models import ActivityAlert
from .services import analyze_athlete, calculate_athlete_metrics


class ActivityDetectionTestCase(TestCase):
    def setUp(self):
        self.now = timezone.now()
        self.coach = User.objects.create_user(
            username='activity-coach',
            password='password123',
        )
        self.organization = Organization.objects.create(
            name='Activity Club',
            slug='activity-club',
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
        self.sport, created = Sport.objects.get_or_create(
            code='judo',
            defaults={'name': 'Дзюдо'},
        )
        self.organization_sport = OrganizationSport.objects.create(
            organization=self.organization,
            sport=self.sport,
            name='Дзюдо',
        )
        self.branch = Branch.objects.create(
            organization=self.organization,
            name='Main',
        )
        self.group = Group.objects.create(
            organization=self.organization,
            branch=self.branch,
            organization_sport=self.organization_sport,
            coach=self.coach,
            name='Activity Group',
        )
        self.achievement = Achievement.objects.create(
            organization=self.organization,
            organization_sport=self.organization_sport,
            sport=self.sport,
            title='Progress',
            importance=PointRule.IMPORTANCE_MEDIUM,
        )

    def create_athlete(self, username, joined_days_ago=120):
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
            first_name=username,
            last_name='Athlete',
            age=12,
            joined_at=self.now - timedelta(days=joined_days_ago),
            sport_level=Student.BELT_WHITE,
            sport_data={'sport_level': Student.BELT_WHITE},
        )
        AthleteGroupMembership.objects.create(
            athlete=student,
            group=self.group,
            is_active=True,
        )

        return student

    def create_session_with_attendance(self, athlete, days_ago, status):
        session = TrainingSession.objects.create(
            organization=self.organization,
            group=self.group,
            coach=self.coach,
            scheduled_at=self.now - timedelta(days=days_ago),
            duration_minutes=60,
            status=TrainingSession.STATUS_COMPLETED,
        )
        Attendance.objects.create(
            session=session,
            athlete=athlete,
            status=status,
            marked_by=self.coach,
            marked_at=session.scheduled_at,
        )

        return session

    def create_points(self, athlete, days_ago, points):
        event = PointEvent.objects.create(
            organization=self.organization,
            student=athlete,
            athlete=athlete,
            group=self.group,
            coach=self.coach,
            created_by=self.coach,
            points=points,
            category=PointRule.CATEGORY_TECHNIQUE,
            importance=PointRule.IMPORTANCE_MEDIUM,
            comment='Activity points',
        )
        event.created_at = self.now - timedelta(days=days_ago)
        event.save(update_fields=['created_at'])

    def create_achievement(self, athlete, days_ago):
        StudentAchievement.objects.create(
            organization=self.organization,
            student=athlete,
            achievement=self.achievement,
            awarded_by=self.coach,
            awarded_at=self.now - timedelta(days=days_ago),
            importance=PointRule.IMPORTANCE_MEDIUM,
        )


class ActivityDetectionRuleTests(ActivityDetectionTestCase):
    def test_stable_activity_does_not_create_alert(self):
        athlete = self.create_athlete('stable')

        for days_ago in (5, 10, 15, 35, 40, 45):
            self.create_session_with_attendance(
                athlete,
                days_ago,
                Attendance.STATUS_PRESENT,
            )

        self.create_points(athlete, 10, 30)
        self.create_points(athlete, 40, 30)
        self.create_achievement(athlete, 10)

        alert, metrics = analyze_athlete(athlete, now=self.now)

        self.assertIsNone(alert)
        self.assertEqual(metrics['attendance_current_30d'], 100)
        self.assertEqual(metrics['attendance_previous_30d'], 100)
        self.assertEqual(metrics['points_change'], 0)

    def test_sharp_decline_creates_explained_high_risk_alert(self):
        athlete = self.create_athlete('decline')

        for days_ago in (35, 40, 45):
            self.create_session_with_attendance(
                athlete,
                days_ago,
                Attendance.STATUS_PRESENT,
            )

        for days_ago in (5, 10, 15):
            self.create_session_with_attendance(
                athlete,
                days_ago,
                Attendance.STATUS_ABSENT,
            )

        self.create_points(athlete, 40, 100)
        self.create_points(athlete, 10, 10)
        self.create_achievement(athlete, 45)

        alert, metrics = analyze_athlete(athlete, now=self.now)

        self.assertIsNotNone(alert)
        self.assertEqual(alert.risk_level, ActivityAlert.RISK_HIGH)
        self.assertIn('посещаемость снизилась', alert.explanation)
        self.assertIn('3 пропуска подряд', alert.explanation)
        self.assertIn('баллы снизились', alert.explanation)
        self.assertIn('одновременно снизились', alert.explanation)
        self.assertEqual(metrics['consecutive_absences'], 3)

    def test_new_athlete_gets_insufficient_data_alert(self):
        athlete = self.create_athlete('newbie', joined_days_ago=2)
        self.create_session_with_attendance(
            athlete,
            1,
            Attendance.STATUS_PRESENT,
        )

        alert, metrics = analyze_athlete(athlete, now=self.now)

        self.assertIsNotNone(alert)
        self.assertEqual(alert.risk_level, ActivityAlert.RISK_INSUFFICIENT_DATA)
        self.assertEqual(alert.title, 'Недостаточно данных')
        self.assertIn('Недостаточно данных', alert.explanation)

    def test_excused_and_exempt_do_not_count_as_consecutive_absences(self):
        athlete = self.create_athlete('excused')

        self.create_session_with_attendance(
            athlete,
            35,
            Attendance.STATUS_PRESENT,
        )
        self.create_session_with_attendance(
            athlete,
            40,
            Attendance.STATUS_PRESENT,
        )
        self.create_session_with_attendance(
            athlete,
            45,
            Attendance.STATUS_PRESENT,
        )
        self.create_session_with_attendance(
            athlete,
            5,
            Attendance.STATUS_EXCUSED,
        )
        self.create_session_with_attendance(
            athlete,
            10,
            Attendance.STATUS_EXEMPT,
        )
        self.create_session_with_attendance(
            athlete,
            15,
            Attendance.STATUS_ABSENT,
        )
        self.create_points(athlete, 40, 20)
        self.create_points(athlete, 10, 20)
        self.create_achievement(athlete, 10)

        metrics = calculate_athlete_metrics(athlete, now=self.now)

        self.assertEqual(metrics['consecutive_absences'], 0)
        self.assertEqual(metrics['excused_or_exempt_current_30d'], 2)
