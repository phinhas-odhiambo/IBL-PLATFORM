from django.test import TestCase
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.accounts.models import User
from .models import StudentProfile


class StudentProfileTests(TestCase):
    def make_user(self, email='student@example.com'):
        return User.objects.create_user(email, password='test-password')

    def test_profile_has_user_relationship_and_required_academics(self):
        profile = StudentProfile.objects.create(
            user=self.make_user(), registration_number='TUK/001', department='Surveying',
            programme='BSc Surveying', year_of_study=3,
        )
        self.assertEqual(profile.user.student_profile, profile)

    def test_registration_number_is_unique(self):
        StudentProfile.objects.create(
            user=self.make_user(), registration_number='TUK/001', department='Surveying',
            programme='BSc Surveying', year_of_study=3,
        )
        with self.assertRaises(IntegrityError):
            StudentProfile.objects.create(
                user=self.make_user('other@example.com'), registration_number='TUK/001',
                department='Planning', programme='BSc Planning', year_of_study=2,
            )

    def test_year_of_study_must_be_positive(self):
        profile = StudentProfile(
            user=self.make_user(), registration_number='TUK/002', department='Surveying',
            programme='BSc Surveying', year_of_study=0,
        )
        with self.assertRaises(ValidationError):
            profile.full_clean()
