from django.test import TestCase
from django.core.exceptions import ValidationError
from django.contrib.gis.geos import Point
from datetime import datetime, timezone

from apps.accounts.models import User
from apps.organizations.models import Organization, OrganizationType
from apps.placements.models import ApprovalStatus, Placement, PlacementStatus
from apps.students.models import StudentProfile
from .models import AttendanceRecord


class AttendanceTests(TestCase):
    def setUp(self):
        student = StudentProfile.objects.create(
            user=User.objects.create_user('student@example.com', password='test-password'),
            registration_number='TUK/001', department='Surveying', programme='BSc Surveying', year_of_study=3,
        )
        self.placement = Placement.objects.create(
            student=student, organization=Organization.objects.create(name='Host', organization_type=OrganizationType.NGO),
            title='Attachment', start_date='2026-01-01', expected_end_date='2026-03-31',
            status=PlacementStatus.APPROVED, approval_status=ApprovalStatus.APPROVED,
        )

    def test_one_attendance_record_per_day(self):
        AttendanceRecord.objects.create(placement=self.placement, attendance_date='2026-01-05')
        with self.assertRaises(Exception):
            AttendanceRecord.objects.create(placement=self.placement, attendance_date='2026-01-05')

    def test_checkout_cannot_precede_checkin(self):
        record = AttendanceRecord(
            placement=self.placement, attendance_date='2026-01-05',
            check_in_at=datetime(2026, 1, 5, 9, tzinfo=timezone.utc),
            check_out_at=datetime(2026, 1, 5, 8, tzinfo=timezone.utc),
        )
        with self.assertRaises(ValidationError):
            record.full_clean()

    def test_negative_accuracy_is_rejected(self):
        record = AttendanceRecord(
            placement=self.placement, attendance_date='2026-01-05',
            check_in_location=Point(36.8, -1.3, srid=4326), check_in_accuracy_meters=-1,
        )
        with self.assertRaises(ValidationError):
            record.full_clean()
