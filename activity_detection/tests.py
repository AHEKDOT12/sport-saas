from datetime import timedelta
import csv
import json
import tempfile

from django.contrib.auth.models import User
from django.core.management import call_command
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
    AuditLog,
    Branch,
    Organization,
    OrganizationMember,
    OrganizationSport,
    Sport,
)

from .models import ActivityAlert
from .dataset import DATASET_FIELDS, export_activity_dataset
from .demo_data import DEMO_PREFIX
from .services import Period, analyze_athlete, calculate_athlete_metrics
from .tasks import (
    build_aggregated_activity_analytics_task,
    calculate_daily_activity_features_task,
    close_stale_activity_alerts_task,
)
from ml.model_registry import load_model
from ml.predictor import ActivityRiskPredictor
from ml.train import train_activity_model


class StaticAnomalyModel:
    def __init__(self, prediction):
        self.prediction = prediction

    def predict(self, matrix):
        return [self.prediction for item in matrix]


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

    def test_resolving_alert_creates_audit_log(self):
        athlete = self.create_athlete('resolve-alert')
        alert = ActivityAlert.objects.create(
            organization=self.organization,
            athlete=athlete,
            group=self.group,
            sport=self.sport,
            risk_level=ActivityAlert.RISK_HIGH,
            title='Risk',
            explanation='Risk explanation',
        )

        alert.resolve(
            self.coach,
            reason='confirmed decline',
            feedback='confirmed',
        )

        self.assertTrue(
            AuditLog.objects.filter(
                organization=self.organization,
                actor=self.coach,
                event=AuditLog.EVENT_ALERT_CLOSED,
                target_id=str(alert.id),
            ).exists()
        )


class ActivityDatasetExportTests(ActivityDetectionTestCase):
    def test_export_dataset_does_not_include_personal_or_medical_data(self):
        athlete = self.create_athlete('dataset-athlete')
        athlete.first_name = 'PrivateName'
        athlete.last_name = 'SecretLast'
        athlete.birth_date = self.now.date() - timedelta(days=4000)
        athlete.emergency_contact = 'private-phone-123'
        athlete.medical_restrictions = 'private-medical-note'
        athlete.save(
            update_fields=[
                'first_name',
                'last_name',
                'birth_date',
                'emergency_contact',
                'medical_restrictions',
            ]
        )
        athlete.user.email = 'private@example.test'
        athlete.user.save(update_fields=['email'])
        self.create_session_with_attendance(
            athlete,
            10,
            Attendance.STATUS_PRESENT,
        )
        self.create_session_with_attendance(
            athlete,
            40,
            Attendance.STATUS_PRESENT,
        )
        self.create_points(athlete, 10, 25)
        self.create_points(athlete, 40, 20)
        self.create_achievement(athlete, 8)

        with tempfile.TemporaryDirectory() as directory:
            csv_path = f'{directory}/dataset.csv'
            rows = export_activity_dataset(
                organization_slug=self.organization.slug,
                date_from=(self.now.date() - timedelta(days=30)).isoformat(),
                date_to=self.now.date().isoformat(),
                sport_code='judo',
                output_format='csv',
                output_path=csv_path,
            )
            with open(csv_path, encoding='utf-8') as file:
                content = file.read()
                file.seek(0)
                exported_rows = list(csv.DictReader(file))

            self.assertEqual(list(exported_rows[0].keys()), DATASET_FIELDS)
            self.assertEqual(len(rows), 1)
            self.assertNotIn('PrivateName', content)
            self.assertNotIn('SecretLast', content)
            self.assertNotIn('private@example.test', content)
            self.assertNotIn('private-phone-123', content)
            self.assertNotIn('private-medical-note', content)

    def test_export_dataset_writes_json(self):
        athlete = self.create_athlete('dataset-json-athlete')
        self.create_session_with_attendance(
            athlete,
            10,
            Attendance.STATUS_PRESENT,
        )

        with tempfile.TemporaryDirectory() as directory:
            json_path = f'{directory}/dataset.json'
            export_activity_dataset(
                organization_slug=self.organization.slug,
                date_from=(self.now.date() - timedelta(days=30)).isoformat(),
                date_to=self.now.date().isoformat(),
                sport_code=None,
                output_format='json',
                output_path=json_path,
            )
            with open(json_path, encoding='utf-8') as file:
                payload = json.load(file)

        self.assertEqual(set(payload[0].keys()), set(DATASET_FIELDS))
        self.assertEqual(payload[0]['sport_code'], 'judo')


class DemoDataGenerationTests(TestCase):
    def test_generate_demo_data_creates_marked_isolated_organizations(self):
        call_command('generate_demo_data')

        olimp = Organization.objects.get(slug='demo-olimp')
        start = Organization.objects.get(slug='demo-start')

        self.assertEqual(olimp.name, 'Академия спорта Олимп')
        self.assertEqual(start.name, 'Спортивный клуб Старт')
        self.assertTrue(olimp.branding_settings['is_demo'])
        self.assertTrue(start.branding_settings['is_demo'])
        self.assertEqual(olimp.organization_sports.count(), 4)
        self.assertEqual(olimp.branches.count(), 2)
        self.assertGreaterEqual(olimp.groups.count(), 8)
        self.assertGreaterEqual(
            olimp.members.filter(
                role__in=[
                    OrganizationMember.ROLE_OWNER,
                    OrganizationMember.ROLE_COACH,
                ],
            ).count(),
            6,
        )
        self.assertGreaterEqual(olimp.students.count(), 80)
        self.assertGreaterEqual(start.students.count(), 32)

        self.assertFalse(
            start.students.filter(group__organization=olimp).exists()
        )
        self.assertFalse(
            olimp.training_sessions.filter(group__organization=start).exists()
        )
        self.assertTrue(
            olimp.students.filter(notes__contains=DEMO_PREFIX).exists()
        )
        self.assertTrue(
            olimp.training_sessions.filter(topic__contains=DEMO_PREFIX).exists()
        )
        self.assertTrue(
            olimp.point_events.filter(comment__contains=DEMO_PREFIX).exists()
        )
        self.assertTrue(
            olimp.student_achievements.filter(
                coach_comment__contains=DEMO_PREFIX,
            ).exists()
        )


class ActivityMlPredictorTests(ActivityDetectionTestCase):
    def get_current_period(self):
        return Period(
            start=self.now - timedelta(days=30),
            end=self.now,
        )

    def get_model_bundle(self, prediction=-1):
        return {
            'model': StaticAnomalyModel(prediction),
            'metadata': {
                'version': 'test-ml-v1',
                'type': 'test_anomaly_model',
            },
        }

    def test_predictor_combines_rules_and_ml_without_confidence_percent(self):
        athlete = self.create_athlete('ml-decline')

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

        predictor = ActivityRiskPredictor(
            model_bundle=self.get_model_bundle(prediction=-1),
        )
        result = predictor.predict_for_athlete(
            athlete,
            self.get_current_period(),
        )

        self.assertEqual(result['strategy'], 'combined')
        self.assertTrue(result['rule_triggered'])
        self.assertTrue(result['ml_triggered'])
        self.assertEqual(result['risk_level'], ActivityAlert.RISK_HIGH)
        self.assertNotIn('confidence', result)
        self.assertIn('No confidence percentage', result['explanation'])

    def test_combined_risk_suppresses_ml_only_signal_for_excused_absences(self):
        athlete = self.create_athlete('ml-excused')

        for days_ago in (35, 40, 45):
            self.create_session_with_attendance(
                athlete,
                days_ago,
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
            Attendance.STATUS_PRESENT,
        )
        self.create_points(athlete, 40, 20)
        self.create_points(athlete, 10, 20)
        self.create_achievement(athlete, 10)

        predictor = ActivityRiskPredictor(
            model_bundle=self.get_model_bundle(prediction=-1),
        )
        result = predictor.predict_for_athlete(
            athlete,
            self.get_current_period(),
        )

        self.assertEqual(result['strategy'], 'ml_suppressed')
        self.assertEqual(result['risk_level'], 'stable')
        self.assertFalse(result['rule_triggered'])
        self.assertTrue(result['ml_triggered'])

    def test_training_saves_model_metadata(self):
        athlete = self.create_athlete('ml-train')

        for days_ago in (5, 10, 15, 35, 40, 45):
            self.create_session_with_attendance(
                athlete,
                days_ago,
                Attendance.STATUS_PRESENT,
            )
        self.create_points(athlete, 10, 30)
        self.create_points(athlete, 40, 30)

        with tempfile.TemporaryDirectory() as directory:
            result = train_activity_model(
                organization_slug=self.organization.slug,
                version='test-model',
                model_dir=directory,
            )
            loaded = load_model(version='test-model', model_dir=directory)

        self.assertEqual(result['metadata']['version'], 'test-model')
        self.assertEqual(result['metadata']['dataset_size'], 1)
        self.assertIn('type', result['metadata'])
        self.assertIn('features', result['metadata'])
        self.assertIn('metrics', result['metadata'])
        self.assertIsNotNone(loaded)


class ActivityBackgroundTaskTests(ActivityDetectionTestCase):
    def test_feature_and_analytics_tasks_run_synchronously(self):
        athlete = self.create_athlete('task-athlete')
        self.create_session_with_attendance(
            athlete,
            5,
            Attendance.STATUS_PRESENT,
        )
        self.create_points(athlete, 5, 15)

        features = calculate_daily_activity_features_task.run(
            self.organization.slug,
        )
        analytics = build_aggregated_activity_analytics_task.run(
            self.organization.slug,
        )

        self.assertEqual(features['calculated'], 1)
        self.assertEqual(analytics['organizations'], 1)
        self.assertEqual(
            analytics['analytics'][0]['organization'],
            self.organization.slug,
        )

    def test_close_stale_alerts_task_resolves_old_alert(self):
        athlete = self.create_athlete('stale-alert-athlete')
        alert = ActivityAlert.objects.create(
            organization=self.organization,
            athlete=athlete,
            group=self.group,
            sport=self.sport,
            risk_level=ActivityAlert.RISK_MEDIUM,
            title='Old alert',
            explanation='Old alert',
        )
        ActivityAlert.objects.filter(id=alert.id).update(
            created_at=timezone.now() - timedelta(days=45),
        )

        result = close_stale_activity_alerts_task.run(
            self.organization.slug,
            days=30,
        )

        alert.refresh_from_db()
        self.assertEqual(result['closed'], 1)
        self.assertEqual(alert.status, ActivityAlert.STATUS_RESOLVED)
