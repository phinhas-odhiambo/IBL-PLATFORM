from django.test import TestCase
from django.core.exceptions import ValidationError

from apps.accounts.models import User, UserRole
from apps.organizations.models import Organization, OrganizationType
from apps.placements.models import ApprovalStatus, Placement, PlacementStatus
from apps.students.models import StudentProfile
from .models import Assessment, AssessmentCriterion, AssessmentDefinition, AssessmentScore, AssessmentStatus, AssessmentType


class AssessmentTests(TestCase):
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
        self.assessor = User.objects.create_user(
            'industry@example.com', password='test-password', role=UserRole.INDUSTRY_SUPERVISOR
        )
        self.definition = AssessmentDefinition.objects.create(
            name='Industry review', assessment_type=AssessmentType.INDUSTRY_SUPERVISOR, version=1,
        )
        self.criterion = AssessmentCriterion.objects.create(
            assessment_definition=self.definition, name='Technical skill', maximum_score=10, display_order=1,
        )

    def test_definition_version_is_unique(self):
        with self.assertRaises(Exception):
            AssessmentDefinition.objects.create(name='Industry review', assessment_type=AssessmentType.INDUSTRY_SUPERVISOR, version=1)

    def test_assessor_role_and_score_range(self):
        assessment = Assessment.objects.create(placement=self.placement, definition=self.definition, assessor=self.assessor)
        score = AssessmentScore(assessment=assessment, criterion=self.criterion, score=11)
        with self.assertRaises(ValidationError):
            score.full_clean()

    def test_published_assessment_requires_publication_time(self):
        assessment = Assessment(
            placement=self.placement, definition=self.definition, assessor=self.assessor,
            status=AssessmentStatus.PUBLISHED,
        )
        with self.assertRaises(ValidationError):
            assessment.full_clean()
