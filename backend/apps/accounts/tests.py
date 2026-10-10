from django.test import TestCase

from .models import AccountStatus, User, UserRole


class UserModelTests(TestCase):
    def test_role_choices_are_defined(self):
        self.assertEqual(
            {choice.value for choice in UserRole},
            {'STUDENT', 'INDUSTRY_SUPERVISOR', 'ACADEMIC_SUPERVISOR', 'ADMIN'},
        )

    def test_account_status_defaults_to_active(self):
        user = User.objects.create_user('student@example.com', password='safe-test-password')
        self.assertEqual(user.account_status, AccountStatus.ACTIVE)
        self.assertTrue(user.is_active)

    def test_email_is_login_identifier(self):
        user = User.objects.create_user('Student@Example.com', password='safe-test-password')
        self.assertEqual(user.email, 'Student@example.com')
        self.assertEqual(User.USERNAME_FIELD, 'email')

    def test_superuser_uses_admin_role(self):
        user = User.objects.create_superuser('admin@example.com', password='safe-test-password')
        self.assertEqual(user.role, UserRole.ADMIN)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
