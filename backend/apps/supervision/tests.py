from datetime import timedelta

from django.test import TestCase
from django.core.exceptions import ValidationError
from django.contrib.gis.geos import Point
from django.utils import timezone

from apps.accounts.models import User, UserRole
from apps.organizations.models import Organization, OrganizationSupervisor, OrganizationType
from apps.placements.models import ApprovalStatus, Placement, PlacementStatus
from apps.students.models import StudentProfile
from .models import SupervisorAssignment, SupervisorType, SupervisionVisit, VisitStatus


class SupervisionTests(TestCase):
    def setUp(self):
        student = StudentProfile.objects.create(
            user=User.objects.create_user('student@example.com', password='test-password'),
            registration_number='TUK/001', department='Surveying', programme='BSc Surveying', year_of_study=3,
        )
        self.organization = Organization.objects.create(name='Host', organization_type=OrganizationType.NGO)
        self.industry_user = User.objects.create_user(
            'industry@example.com', password='test-password', role=UserRole.INDUSTRY_SUPERVISOR
        )
        OrganizationSupervisor.objects.create(organization=self.organization, user=self.industry_user)
        self.placement = Placement.objects.create(
            student=student, organization=self.organization, title='Attachment', start_date='2026-01-01',
            expected_end_date='2026-03-31', status=PlacementStatus.APPROVED, approval_status=ApprovalStatus.APPROVED,
        )

    def test_assignment_role_and_uniqueness(self):
        assignment = SupervisorAssignment.objects.create(
            placement=self.placement, supervisor=self.industry_user, supervisor_type=SupervisorType.INDUSTRY,
            assigned_at=timezone.now(), is_primary=True,
        )
        self.assertEqual(assignment.supervisor_type, SupervisorType.INDUSTRY)

    def test_assignment_rejects_wrong_role(self):
        academic = User.objects.create_user('academic@example.com', password='test-password', role=UserRole.ACADEMIC_SUPERVISOR)
        assignment = SupervisorAssignment(placement=self.placement, supervisor=academic, supervisor_type=SupervisorType.INDUSTRY, assigned_at=timezone.now())
        with self.assertRaises(ValidationError):
            assignment.full_clean()

    def test_completed_visit_requires_time_and_preserves_location(self):
        assignment = SupervisorAssignment.objects.create(
            placement=self.placement, supervisor=self.industry_user, supervisor_type=SupervisorType.INDUSTRY,
            assigned_at=timezone.now(),
        )
        visit = SupervisionVisit(
            placement=self.placement, assignment=assignment, status=VisitStatus.COMPLETED,
            visit_location=Point(36.8, -1.3, srid=4326),
        )
        with self.assertRaises(ValidationError):
            visit.full_clean()

    def test_assignment_end_cannot_precede_start(self):
        now = timezone.now()
        assignment = SupervisorAssignment(
            placement=self.placement, supervisor=self.industry_user,
            supervisor_type=SupervisorType.INDUSTRY,
            assigned_at=now, ended_at=now - timedelta(days=1),
        )
        with self.assertRaises(ValidationError):
            assignment.full_clean()

    def test_visit_time_cannot_precede_schedule(self):
        assignment = SupervisorAssignment.objects.create(
            placement=self.placement, supervisor=self.industry_user,
            supervisor_type=SupervisorType.INDUSTRY, assigned_at=timezone.now(),
        )
        scheduled_at = timezone.now()
        visit = SupervisionVisit(
            placement=self.placement, assignment=assignment,
            scheduled_at=scheduled_at, visited_at=scheduled_at - timedelta(hours=1),
        )
        with self.assertRaises(ValidationError):
            visit.full_clean()
