from django.test import TestCase
from django.core.exceptions import ValidationError

from apps.accounts.models import User
from apps.organizations.models import Organization, OrganizationType
from apps.placements.models import ApprovalStatus, Placement, PlacementStatus
from apps.students.models import StudentProfile
from .models import EntryType, LogbookEntry, LogbookStatus


class LogbookTests(TestCase):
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

    def test_daily_entry_requires_one_day(self):
        entry = LogbookEntry(
            placement=self.placement, entry_type=EntryType.DAILY, period_start='2026-01-05', period_end='2026-01-06',
            tasks_performed='Mapping',
        )
        with self.assertRaises(ValidationError):
            entry.full_clean()

    def test_weekly_period_and_hours_validation(self):
        entry = LogbookEntry(
            placement=self.placement, entry_type=EntryType.WEEKLY, period_start='2026-01-05', period_end='2026-01-11',
            tasks_performed='Mapping', hours_worked=-1,
        )
        with self.assertRaises(ValidationError):
            entry.full_clean()

    def test_revision_status_is_available(self):
        entry = LogbookEntry.objects.create(
            placement=self.placement, entry_type=EntryType.DAILY, period_start='2026-01-05', period_end='2026-01-05',
            tasks_performed='Mapping', status=LogbookStatus.REVISION_REQUIRED,
        )
        self.assertEqual(entry.status, LogbookStatus.REVISION_REQUIRED)
