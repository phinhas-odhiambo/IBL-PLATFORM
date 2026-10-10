from django.test import TestCase
from django.core.exceptions import ValidationError
from django.contrib.gis.geos import Point
from django.utils import timezone

from apps.accounts.models import User, UserRole
from apps.organizations.models import Organization, OrganizationSupervisor, OrganizationType
from apps.students.models import StudentProfile
from .models import (
    Application, ApplicationStatus, ApprovalStatus, Completion, CompletionStatus,
    FinalReport, FinalReportStatus, Placement, PlacementStatus,
)


class PlacementTests(TestCase):
    def setUp(self):
        self.student = StudentProfile.objects.create(
            user=User.objects.create_user('student@example.com', password='test-password'),
            registration_number='TUK/001', department='Surveying', programme='BSc Surveying', year_of_study=3,
        )
        self.organization = Organization.objects.create(name='Host', organization_type=OrganizationType.PRIVATE_COMPANY)
        self.industry = OrganizationSupervisor.objects.create(
            organization=self.organization,
            user=User.objects.create_user('industry@example.com', password='test-password', role=UserRole.INDUSTRY_SUPERVISOR),
        )
        self.industry_user = self.industry.user
        self.academic = User.objects.create_user(
            'academic@example.com', password='test-password', role=UserRole.ACADEMIC_SUPERVISOR
        )

    def make_placement(self, **kwargs):
        values = dict(
            student=self.student, organization=self.organization, industry_supervisor=self.industry,
            academic_supervisor=self.academic, title='Survey attachment', start_date='2026-01-01',
            expected_end_date='2026-03-31', placement_location=Point(36.8, -1.3, srid=4326),
        )
        values.update(kwargs)
        return Placement(**values)

    def test_date_validation(self):
        with self.assertRaises(ValidationError):
            self.make_placement(expected_end_date='2025-12-31').full_clean()

    def test_active_requires_approval(self):
        with self.assertRaises(ValidationError):
            self.make_placement(status=PlacementStatus.ACTIVE).full_clean()

    def test_industry_supervisor_must_belong_to_organization(self):
        other = Organization.objects.create(name='Other', organization_type=OrganizationType.NGO)
        supervisor = OrganizationSupervisor.objects.create(
            organization=other,
            user=User.objects.create_user('other-industry@example.com', password='test-password', role=UserRole.INDUSTRY_SUPERVISOR),
        )
        with self.assertRaises(ValidationError):
            self.make_placement(industry_supervisor=supervisor).full_clean()

    def make_application(self, **kwargs):
        values = dict(
            student=self.student, organization=self.organization, title='Survey attachment',
            start_date='2026-01-01', expected_end_date='2026-03-31',
        )
        values.update(kwargs)
        return Application(**values)

    def make_approved_application(self):
        now = timezone.now()
        application = self.make_application(
            status=ApplicationStatus.APPROVED, submitted_at=now,
            organization_decided_by=self.industry_user, organization_decided_at=now,
            final_approved_by=self.academic, final_approved_at=now,
        )
        application.save()
        return application

    def test_application_requires_valid_dates_and_submission_metadata(self):
        with self.assertRaises(ValidationError):
            self.make_application(expected_end_date='2025-12-31').full_clean()
        with self.assertRaises(ValidationError):
            self.make_application(status=ApplicationStatus.SUBMITTED).full_clean()

    def test_application_approval_requires_organization_decision_and_actor(self):
        with self.assertRaises(ValidationError):
            self.make_application(
                status=ApplicationStatus.APPROVED, submitted_at=timezone.now(),
                final_approved_by=self.academic, final_approved_at=timezone.now(),
            ).full_clean()

    def test_placement_must_match_approved_application(self):
        application = self.make_application(status=ApplicationStatus.SUBMITTED, submitted_at=timezone.now())
        application.save()
        with self.assertRaises(ValidationError):
            self.make_placement(application=application).full_clean()

        approved = self.make_approved_application()
        placement = self.make_placement(application=approved, status=PlacementStatus.PENDING_SETUP)
        placement.full_clean()

    def test_application_can_be_converted_after_placement_is_created(self):
        application = self.make_approved_application()
        placement = self.make_placement(application=application)
        placement.save()
        application.status = ApplicationStatus.CONVERTED
        application.converted_at = timezone.now()
        application.save()
        self.assertEqual(placement.application, application)

    def test_active_placement_requires_activation_time(self):
        with self.assertRaises(ValidationError):
            self.make_placement(
                status=PlacementStatus.ACTIVE, approval_status=ApprovalStatus.APPROVED
            ).full_clean()

    def test_approved_report_is_immutable(self):
        application = self.make_approved_application()
        placement = self.make_placement(application=application)
        placement.save()
        now = timezone.now()
        report = FinalReport.objects.create(
            placement=placement, title='Final report', status=FinalReportStatus.APPROVED,
            submitted_at=now, approved_at=now, reviewer=self.academic,
        )
        report.title = 'Changed report'
        with self.assertRaises(ValidationError):
            report.save()

    def test_completion_requires_approved_final_report(self):
        application = self.make_approved_application()
        placement = self.make_placement(application=application)
        placement.save()
        completion = Completion(
            placement=placement, status=CompletionStatus.APPROVED,
            approved_by=self.academic, approved_at=timezone.now(), completed_at=timezone.now(),
        )
        with self.assertRaises(ValidationError):
            completion.full_clean()

    def test_completion_is_one_per_placement_and_requires_approved_report(self):
        application = self.make_approved_application()
        placement = self.make_placement(application=application)
        placement.save()
        now = timezone.now()
        report = FinalReport.objects.create(
            placement=placement, title='Final report', status=FinalReportStatus.APPROVED,
            submitted_at=now, approved_at=now, reviewer=self.academic,
        )
        completion = Completion.objects.create(
            placement=placement, final_report=report, status=CompletionStatus.APPROVED,
            verified_hours='120.00', approved_by=self.academic,
            approved_at=now, completed_at=now,
        )
        self.assertEqual(completion.status, CompletionStatus.APPROVED)
        with self.assertRaises(Exception):
            Completion.objects.create(placement=placement)
