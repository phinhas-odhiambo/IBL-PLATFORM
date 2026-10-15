from datetime import date

from django.test import TestCase
from django.conf import settings
from django.contrib.auth.hashers import check_password
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.accounts.models import SyncCredential, User, UserRole
from apps.attendance.models import AttendanceEvent, AttendanceEventType, AttendanceRecord, GPSAccuracyClass
from apps.logbooks.models import EntryType, LogbookEntry, LogbookStatus
from apps.organizations.models import Organization, OrganizationSupervisor, OrganizationType
from apps.placements.models import (
    Application, ApplicationStatus, ApprovalStatus, Placement, PlacementDocument,
    PlacementDocumentStatus, PlacementStatus,
)
from apps.students.models import StudentProfile
from apps.supervision.models import SupervisorAssignment, SupervisorType


class HealthAndEnrollmentApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.payload = {
            'installationId': 'new-phone-installation',
            'email': 'new.student@example.com',
            'registrationNumber': 'TUK/NEW-001',
            'firstName': 'New',
            'lastName': 'Student',
            'phoneNumber': '+254700000001',
            'department': 'Surveying',
            'programme': 'BSc Surveying',
            'yearOfStudy': 3,
        }

    def test_health_is_json_and_enrollment_creates_student_and_credential(self):
        health = self.client.get('/api/health/')
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.data['status'], 'ok')
        self.assertEqual(health.data['service'], 'ibl-api')
        self.assertEqual(health['Content-Type'].split(';')[0], 'application/json')

        response = self.client.post('/api/v1/sync/enroll/', self.payload, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertIn('syncToken', response.data)
        self.assertEqual(response.data['student']['registrationNumber'], self.payload['registrationNumber'])
        user = User.objects.get(email=self.payload['email'])
        profile = StudentProfile.objects.get(user=user)
        self.assertEqual(profile.registration_number, self.payload['registrationNumber'])
        self.assertEqual(SyncCredential.objects.filter(user=user, installation_id=self.payload['installationId'], revoked_at__isnull=True).count(), 1)

        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=response.data['syncToken'])
        protected = self.client.get('/api/v1/students/me/')
        self.assertEqual(protected.status_code, 200)
        self.assertEqual(protected.data['id'], str(profile.id))

    def test_repeated_enrollment_reuses_profile_and_rotates_same_installation_credential(self):
        first = self.client.post('/api/v1/sync/enroll/', self.payload, format='json')
        self.assertEqual(first.status_code, 201)
        first_token = first.data['syncToken']
        second = self.client.post('/api/v1/sync/enroll/', self.payload, format='json')
        self.assertEqual(second.status_code, 201)
        user = User.objects.get(email=self.payload['email'])
        self.assertEqual(StudentProfile.objects.filter(user=user).count(), 1)
        self.assertEqual(SyncCredential.objects.filter(user=user, installation_id=self.payload['installationId'], revoked_at__isnull=True).count(), 1)
        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=first_token)
        self.assertEqual(self.client.get('/api/v1/students/me/').status_code, 401)
        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=second.data['syncToken'])
        self.assertEqual(self.client.get('/api/v1/students/me/').status_code, 200)

    def test_enrollment_ignores_stale_sync_token_but_protected_api_does_not(self):
        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN='stale-or-expired-token')
        response = self.client.post('/api/v1/sync/enroll/', self.payload, format='json')
        self.assertEqual(response.status_code, 201)

        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=response.data['syncToken'])
        self.assertEqual(self.client.get('/api/v1/students/me/').status_code, 200)

        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN='stale-or-expired-token')
        self.assertEqual(self.client.get('/api/v1/students/me/').status_code, 401)

        self.client.credentials()
        self.assertEqual(self.client.get('/api/v1/students/me/').status_code, 401)

    def test_enrollment_rejects_invalid_data_and_conflicting_identity(self):
        invalid = dict(self.payload, email='not-an-email')
        self.assertEqual(self.client.post('/api/v1/sync/enroll/', invalid, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/v1/sync/enroll/', self.payload, format='json').status_code, 201)
        conflict = dict(self.payload, registrationNumber='TUK/NEW-002')
        self.assertEqual(self.client.post('/api/v1/sync/enroll/', conflict, format='json').status_code, 409)

    def test_enrollment_does_not_issue_student_token_to_nonstudent_account(self):
        User.objects.create_user(self.payload['email'], role=UserRole.ACADEMIC_SUPERVISOR)
        response = self.client.post('/api/v1/sync/enroll/', self.payload, format='json')
        self.assertEqual(response.status_code, 409)
        self.assertNotIn('syncToken', response.data)
        self.assertFalse(StudentProfile.objects.filter(registration_number=self.payload['registrationNumber']).exists())

    def test_existing_student_can_sign_in_and_use_the_same_sync_identity(self):
        enrolled = self.client.post('/api/v1/sync/enroll/', self.payload, format='json')
        self.assertEqual(enrolled.status_code, 201)
        user = User.objects.get(email=self.payload['email'])
        profile = user.student_profile
        response = self.client.post('/api/v1/sync/login/', {
            'installationId': 'new-phone-installation',
            'email': self.payload['email'],
            'registrationNumber': self.payload['registrationNumber'],
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['student']['id'], str(profile.id))
        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=response.data['syncToken'])
        self.assertEqual(self.client.get('/api/v1/students/me/').status_code, 200)
        self.assertEqual(User.objects.filter(email=self.payload['email']).count(), 1)
        self.assertEqual(StudentProfile.objects.filter(user=user).count(), 1)

    def test_student_login_rejects_supervisor_and_invalid_identity(self):
        supervisor = User.objects.create_user('supervisor-login@example.com', role=UserRole.ACADEMIC_SUPERVISOR)
        response = self.client.post('/api/v1/sync/login/', {
            'installationId': 'supervisor-installation',
            'email': supervisor.email,
            'registrationNumber': 'SUP-001',
        }, format='json')
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data, {'detail': 'Invalid student credentials.'})
        response = self.client.post('/api/v1/sync/login/', {
            'installationId': 'unknown-installation',
            'email': self.payload['email'],
            'registrationNumber': 'WRONG-001',
        }, format='json')
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response['Content-Type'].split(';')[0], 'application/json')

    def test_enrolled_mobile_student_application_is_visible_to_faculty_dashboard(self):
        organization = Organization.objects.create(
            name='Integration Host', organization_type=OrganizationType.PRIVATE_COMPANY,
        )
        enrolled = self.client.post('/api/v1/sync/enroll/', self.payload, format='json')
        self.assertEqual(enrolled.status_code, 201)
        student = StudentProfile.objects.get(registration_number=self.payload['registrationNumber'])

        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=enrolled.data['syncToken'])
        application = self.client.post('/api/v1/applications/', {
            'organizationId': str(organization.id),
            'title': 'Mobile integration placement',
            'organizationDepartment': 'Engineering',
            'description': 'Created through the mobile API contract.',
            'objectives': 'Verify the dashboard round trip.',
            'startDate': '2026-05-01',
            'expectedEndDate': '2026-08-31',
        }, format='json')
        self.assertEqual(application.status_code, 201)
        self.assertEqual(application.data['studentId'], str(student.id))
        application_id = application.data['id']

        faculty = User.objects.create_user(
            'integration.faculty@example.test', password='test-password',
            role=UserRole.ACADEMIC_SUPERVISOR,
        )
        faculty_client = APIClient()
        self.assertTrue(faculty_client.login(email=faculty.email, password='test-password'))
        dashboard = faculty_client.get('/api/v1/applications/')
        self.assertEqual(dashboard.status_code, 200)
        self.assertEqual([item['id'] for item in dashboard.data], [application_id])
        self.assertEqual(dashboard.data[0]['studentRegistrationNumber'], self.payload['registrationNumber'])
        self.assertEqual(StudentProfile.objects.filter(registration_number=self.payload['registrationNumber']).count(), 1)
        self.assertEqual(Application.objects.filter(pk=application_id, student=student).count(), 1)

    def test_lan_host_is_allowed_without_wildcard_cors(self):
        self.assertIn('localhost', settings.ALLOWED_HOSTS)
        self.assertIn('127.0.0.1', settings.ALLOWED_HOSTS)
        self.assertIn('192.168.0.186', settings.ALLOWED_HOSTS)
        self.assertFalse(settings.CORS_ALLOW_ALL_ORIGINS)


class StudentPasswordAuthApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def payload(self, email, registration):
        return {
            'installationId': f'install-{registration}',
            'fullName': f'{registration} Student',
            'registrationNumber': registration,
            'email': email,
            'phoneNumber': '+254700000010',
            'department': 'Surveying',
            'programme': 'BSc Surveying',
            'yearOfStudy': 3,
            'password': 'StrongStudent123!',
            'passwordConfirmation': 'StrongStudent123!',
        }

    def register(self, email, registration):
        return self.client.post('/api/v1/students/register/', self.payload(email, registration), format='json')

    def test_registration_creates_hashed_student_identity_and_duplicate_rules(self):
        response = self.register('student.a@example.test', 'REG001')
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(email='student.a@example.test')
        self.assertEqual(user.role, UserRole.STUDENT)
        self.assertNotEqual(user.password, 'StrongStudent123!')
        self.assertTrue(check_password('StrongStudent123!', user.password))
        self.assertEqual(StudentProfile.objects.get(user=user).registration_number, 'REG001')
        self.assertEqual(self.register('student.a@example.test', 'REG002').status_code, 409)
        self.assertEqual(self.register('student.b@example.test', 'REG001').status_code, 409)

    def test_password_login_returns_canonical_identity_and_rejects_wrong_roles(self):
        self.assertEqual(self.register('student.a@example.test', 'REG001').status_code, 201)
        response = self.client.post('/api/v1/students/login/', {
            'installationId': 'student-a-phone', 'email': 'student.a@example.test', 'password': 'StrongStudent123!',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        profile = StudentProfile.objects.get(registration_number='REG001')
        self.assertEqual(response.data['student']['id'], str(profile.id))
        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=response.data['syncToken'])
        self.assertEqual(self.client.get('/api/v1/students/me/').data['id'], str(profile.id))
        self.client.credentials()
        self.assertEqual(self.client.post('/api/v1/students/login/', {
            'installationId': 'student-a-phone', 'email': 'student.a@example.test', 'password': 'wrong-password',
        }, format='json').status_code, 401)
        User.objects.create_user('supervisor@example.test', password='Supervisor123!', role=UserRole.ACADEMIC_SUPERVISOR)
        self.assertEqual(self.client.post('/api/v1/students/login/', {
            'installationId': 'supervisor-phone', 'email': 'supervisor@example.test', 'password': 'Supervisor123!',
        }, format='json').status_code, 401)

    def test_authenticated_student_without_placement_gets_json_null(self):
        self.assertEqual(self.register('student.no-placement@example.test', 'REG-NOPLACE').status_code, 201)
        login = self.client.post('/api/v1/students/login/', {
            'installationId': 'no-placement-phone',
            'email': 'student.no-placement@example.test',
            'password': 'StrongStudent123!',
        }, format='json')
        self.assertEqual(login.status_code, 200)
        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=login.data['syncToken'])
        response = self.client.get('/api/v1/placements/current/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'].split(';')[0], 'application/json')
        self.assertEqual(response.content, b'null')
        self.assertIsNone(response.json())

    def test_password_login_bootstrap_endpoints_are_available_without_placement(self):
        self.assertEqual(self.register('student.bootstrap@example.test', 'REG-BOOTSTRAP').status_code, 201)
        login = self.client.post('/api/v1/students/login/', {
            'installationId': 'bootstrap-phone',
            'email': 'student.bootstrap@example.test',
            'password': 'StrongStudent123!',
        }, format='json')
        self.assertEqual(login.status_code, 200)
        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=login.data['syncToken'])

        for path in (
            '/api/v1/students/me/',
            '/api/v1/placements/current/',
            '/api/v1/attendance/',
            '/api/v1/logbooks/',
            '/api/v1/documents/',
            '/api/v1/notifications/',
            '/api/v1/reports/',
            '/api/v1/completion/',
            '/api/v1/supervision/',
            '/api/v1/assessments/',
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

        completion = self.client.get('/api/v1/completion/')
        self.assertEqual(completion['Content-Type'].split(';')[0], 'application/json')
        self.assertEqual(completion.content, b'null')
        self.assertIsNone(completion.json())

    def test_authenticated_student_with_current_placement_gets_json_object(self):
        self.assertEqual(self.register('student.with-placement@example.test', 'REG-PLACED').status_code, 201)
        student = StudentProfile.objects.get(registration_number='REG-PLACED')
        organization = Organization.objects.create(
            name='Current Placement Host', organization_type=OrganizationType.PRIVATE_COMPANY,
        )
        placement = Placement.objects.create(
            student=student, organization=organization, title='Current attachment',
            start_date='2026-01-01', expected_end_date='2026-03-31',
            status=PlacementStatus.ACTIVE, approval_status=ApprovalStatus.APPROVED,
            activated_at=timezone.now(),
        )
        login = self.client.post('/api/v1/students/login/', {
            'installationId': 'current-placement-phone',
            'email': 'student.with-placement@example.test',
            'password': 'StrongStudent123!',
        }, format='json')
        self.assertEqual(login.status_code, 200)
        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=login.data['syncToken'])
        response = self.client.get('/api/v1/placements/current/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'].split(';')[0], 'application/json')
        self.assertEqual(response.data['id'], str(placement.id))
        self.assertEqual(response.data['title'], 'Current attachment')

    def test_two_registered_students_receive_separate_authenticated_identities(self):
        self.assertEqual(self.register('student.a@example.test', 'REG001').status_code, 201)
        self.assertEqual(self.register('student.b@example.test', 'REG002').status_code, 201)
        tokens = []
        for email, installation in [('student.a@example.test', 'a-phone'), ('student.b@example.test', 'b-phone')]:
            response = self.client.post('/api/v1/students/login/', {
                'installationId': installation, 'email': email, 'password': 'StrongStudent123!',
            }, format='json')
            self.assertEqual(response.status_code, 200)
            tokens.append(response.data['syncToken'])
        for token, registration in zip(tokens, ['REG001', 'REG002']):
            self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=token)
            response = self.client.get('/api/v1/students/me/')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data['registrationNumber'], registration)

    def test_password_authenticated_student_records_are_visible_to_faculty(self):
        self.assertEqual(self.register('student.a@example.test', 'REG001').status_code, 201)
        organization = Organization.objects.create(name='Password Flow Host', organization_type=OrganizationType.PRIVATE_COMPANY)
        student = StudentProfile.objects.get(registration_number='REG001')
        placement = Placement.objects.create(
            student=student, organization=organization, title='Password flow placement',
            start_date='2026-01-01', expected_end_date='2026-03-31',
            status=PlacementStatus.ACTIVE, approval_status=ApprovalStatus.APPROVED,
            activated_at=timezone.now(),
        )
        login = self.client.post('/api/v1/students/login/', {
            'installationId': 'student-a-phone', 'email': 'student.a@example.test', 'password': 'StrongStudent123!',
        }, format='json')
        self.assertEqual(login.status_code, 200)
        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=login.data['syncToken'])
        application = self.client.post('/api/v1/applications/', {
            'organizationId': str(organization.id), 'title': 'Password application',
            'organizationDepartment': 'Engineering', 'description': 'Student-created application',
            'objectives': 'Verify ownership', 'startDate': '2026-01-01', 'expectedEndDate': '2026-03-31',
        }, format='json')
        self.assertEqual(application.status_code, 201)
        attendance = self.client.post('/api/v1/attendance/events/', {
            'placementId': str(placement.id), 'attendanceDate': '2026-02-02', 'eventType': 'CHECK_IN',
            'occurredAt': '2026-02-02T08:00:00Z', 'accuracyMeters': 10,
            'clientMutationId': 'password-flow-check-in', 'latitude': -1.2921, 'longitude': 36.8219,
        }, format='json')
        self.assertEqual(attendance.status_code, 201)
        logbook = self.client.post('/api/v1/logbooks/', {
            'entryType': 'DAILY', 'periodStart': '2026-02-02', 'periodEnd': '2026-02-02',
            'title': 'Password flow logbook', 'description': 'Student-created logbook',
            'tasksPerformed': 'Completed field work', 'hoursWorked': '7.50',
        }, format='json')
        self.assertEqual(logbook.status_code, 201)
        faculty = User.objects.create_user('faculty-password-flow@example.test', password='Faculty123!', role=UserRole.ACADEMIC_SUPERVISOR)
        faculty_client = APIClient()
        self.assertTrue(faculty_client.login(email=faculty.email, password='Faculty123!'))
        dashboard = faculty_client.get(f'/api/v1/faculty/students/{student.id}/360/')
        self.assertEqual(dashboard.status_code, 200)
        self.assertEqual(dashboard.data['student']['registrationNumber'], 'REG001')
        self.assertEqual(dashboard.data['placements'][0]['id'], str(placement.id))
        self.assertEqual(dashboard.data['attendance'][0]['events'][0]['id'], attendance.data['id'])
        self.assertEqual(dashboard.data['logbooks'][0]['id'], logbook.data['id'])


class FacultyAuthApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.payload = {
            'fullName': 'Faculty User', 'email': 'faculty.bridge@example.com',
            'phone': '+254 700 123 456', 'password': 'SecureFaculty123!',
            'passwordConfirmation': 'SecureFaculty123!',
        }

    def create_account(self, payload=None):
        return self.client.post('/api/v1/faculty/accounts/', payload or self.payload, format='json')

    def test_account_creation_hashes_password_and_hides_secret(self):
        response = self.create_account()
        self.assertEqual(response.status_code, 201)
        self.assertNotIn('password', response.data)
        self.assertNotIn('passwordConfirmation', response.data)
        user = User.objects.get(email=self.payload['email'])
        self.assertEqual(user.role, UserRole.ACADEMIC_SUPERVISOR)
        self.assertTrue(check_password(self.payload['password'], user.password))
        self.assertEqual(user.phone_number, self.payload['phone'])

    def test_account_creation_rejects_duplicate_invalid_email_weak_password_and_mismatch(self):
        self.assertEqual(self.create_account().status_code, 201)
        self.assertEqual(self.create_account().status_code, 409)
        invalid_email = dict(self.payload, email='not-an-email')
        self.assertEqual(self.create_account(invalid_email).status_code, 400)
        weak = dict(self.payload, email='weak@example.com', password='password', passwordConfirmation='password')
        self.assertEqual(self.create_account(weak).status_code, 400)
        mismatch = dict(self.payload, email='mismatch@example.com', passwordConfirmation='Different123!')
        self.assertEqual(self.create_account(mismatch).status_code, 400)

    def test_non_faculty_cannot_access_faculty_api(self):
        user = User.objects.create_user('student-auth@example.com', password='Student123!', role=UserRole.STUDENT)
        self.client.force_login(user)
        self.assertEqual(self.client.get('/api/v1/faculty/students/').status_code, 403)

    def test_faculty_login_creates_session_and_reads_all_dashboard_collections(self):
        self.assertEqual(self.create_account().status_code, 201)
        response = self.client.post('/api/v1/faculty/session/', {
            'email': f"  {self.payload['email'].upper()}  ", 'password': self.payload['password'],
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['authenticated'])
        self.assertEqual(response.data['user']['role'], UserRole.ACADEMIC_SUPERVISOR)
        for route in [
            '/api/v1/applications/', '/api/v1/faculty/students/', '/api/v1/placements/',
            '/api/v1/faculty/attendance/', '/api/v1/faculty/logbooks/',
            '/api/v1/faculty/documents/',
        ]:
            self.assertEqual(self.client.get(route).status_code, 200, route)
        self.assertEqual(self.client.delete('/api/v1/faculty/session/').status_code, 204)
        self.assertEqual(self.client.get('/api/v1/faculty/students/').status_code, 403)

    def test_invalid_credentials_and_non_faculty_are_rejected_without_diagnostic_details(self):
        invalid = self.client.post('/api/v1/faculty/session/', {
            'email': self.payload['email'], 'password': 'WrongPassword123!',
        }, format='json')
        self.assertEqual(invalid.status_code, 401)
        self.assertEqual(invalid.data, {'detail': 'Invalid faculty credentials.'})

        User.objects.create_user('student-login@example.com', password='Student123!', role=UserRole.STUDENT)
        non_faculty = self.client.post('/api/v1/faculty/session/', {
            'email': 'student-login@example.com', 'password': 'Student123!',
        }, format='json')
        self.assertEqual(non_faculty.status_code, 401)
        self.assertEqual(non_faculty.data, {'detail': 'Invalid faculty credentials.'})

    def test_session_login_remains_csrf_protected(self):
        self.assertEqual(self.create_account().status_code, 201)
        client = APIClient(enforce_csrf_checks=True)
        csrf_response = client.get('/api/v1/faculty/session/')
        token = csrf_response.cookies['csrftoken'].value
        login_data = {'email': self.payload['email'], 'password': self.payload['password']}
        self.assertEqual(client.post('/api/v1/faculty/session/', login_data, format='json').status_code, 403)
        self.assertEqual(client.post('/api/v1/faculty/session/', login_data, format='json', HTTP_X_CSRFTOKEN=token).status_code, 200)

    def test_production_cross_site_session_and_csrf_cookies_are_usable(self):
        with self.settings(
            DEBUG=False,
            SESSION_COOKIE_SECURE=True,
            CSRF_COOKIE_SECURE=True,
            SESSION_COOKIE_SAMESITE='None',
            CSRF_COOKIE_SAMESITE='None',
            CSRF_TRUSTED_ORIGINS=['https://ibl-platform-dashboard.vercel.app'],
        ):
            self.assertEqual(self.create_account().status_code, 201)
            client = APIClient(enforce_csrf_checks=True)
            csrf_response = client.get(
                '/api/v1/faculty/session/',
                HTTP_ORIGIN='https://ibl-platform-dashboard.vercel.app',
            )
            token = csrf_response.cookies['csrftoken'].value
            self.assertEqual(csrf_response.cookies['csrftoken']['samesite'], 'None')
            registration = client.post(
                '/api/v1/faculty/accounts/',
                {
                    **self.payload,
                    'email': 'cross-site-registration@example.com',
                },
                format='json',
                HTTP_ORIGIN='https://ibl-platform-dashboard.vercel.app',
                HTTP_X_CSRFTOKEN=token,
            )
            self.assertEqual(registration.status_code, 201)
            login = client.post(
                '/api/v1/faculty/session/',
                {'email': self.payload['email'], 'password': self.payload['password']},
                format='json',
                HTTP_ORIGIN='https://ibl-platform-dashboard.vercel.app',
                HTTP_X_CSRFTOKEN=token,
            )
            self.assertEqual(login.status_code, 200)
            self.assertEqual(login.cookies['sessionid']['samesite'], 'None')


class ApplicationApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(
            name='Host', organization_type=OrganizationType.PRIVATE_COMPANY,
        )
        self.student_user = User.objects.create_user(
            'student@example.com', password='test-password', role=UserRole.STUDENT,
        )
        self.student = StudentProfile.objects.create(
            user=self.student_user, registration_number='TUK/001',
            department='Surveying', programme='BSc Surveying', year_of_study=3,
        )
        self.other_user = User.objects.create_user(
            'other@example.com', password='test-password', role=UserRole.STUDENT,
        )
        self.other_student = StudentProfile.objects.create(
            user=self.other_user, registration_number='TUK/002',
            department='Planning', programme='BSc Planning', year_of_study=3,
        )
        self.faculty = User.objects.create_user(
            'faculty@example.com', password='test-password',
            role=UserRole.ADMIN, is_staff=True,
        )
        self.token = SyncCredential.issue(self.student_user, 'test-installation')[1]
        self.other_token = SyncCredential.issue(self.other_user, 'other-installation')[1]

    def sync(self, token):
        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=token)

    def test_student_can_create_and_submit_application(self):
        self.sync(self.token)
        response = self.client.post('/api/v1/applications/', {
            'organizationId': str(self.organization.id),
            'title': 'Survey attachment',
            'organizationDepartment': 'Engineering',
            'description': 'Placement description',
            'objectives': 'Build practical experience',
            'startDate': '2026-01-01',
            'expectedEndDate': '2026-03-31',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        application_id = response.data['id']
        self.assertEqual(str(response.data['organizationId']), str(self.organization.id))

        response = self.client.post(f'/api/v1/applications/{application_id}/submit/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], ApplicationStatus.SUBMITTED)
        self.assertEqual(
            Application.objects.get(pk=application_id).submitted_at.date(), timezone.localdate(),
        )

    def test_student_cannot_access_another_students_application(self):
        application = Application.objects.create(
            student=self.other_student, organization=self.organization,
            title='Private application', start_date='2026-01-01',
            expected_end_date='2026-03-31',
        )
        self.sync(self.token)
        response = self.client.get(f'/api/v1/applications/{application.id}/')
        self.assertEqual(response.status_code, 404)

        self.sync(self.other_token)
        response = self.client.get('/api/v1/applications/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [str(application.id)])

    def test_faculty_can_request_changes_and_student_can_resubmit(self):
        application = Application.objects.create(
            student=self.student, organization=self.organization,
            title='Placement', start_date='2026-01-01',
            expected_end_date='2026-03-31', status=ApplicationStatus.SUBMITTED,
            submitted_at='2026-01-01T10:00:00Z',
        )
        self.assertTrue(self.client.login(email='faculty@example.com', password='test-password'))
        response = self.client.post(f'/api/v1/applications/{application.id}/review/', {
            'decision': 'CHANGES_REQUESTED', 'reason': 'Add clearer objectives',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], ApplicationStatus.CHANGES_REQUESTED)

        self.sync(self.token)
        response = self.client.post(f'/api/v1/applications/{application.id}/submit/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], ApplicationStatus.SUBMITTED)

    def test_application_flow_round_trips_between_mobile_and_faculty_dashboard(self):
        self.sync(self.token)
        response = self.client.post('/api/v1/applications/', {
            'organizationId': str(self.organization.id),
            'title': 'End-to-end placement',
            'organizationDepartment': 'Engineering',
            'description': 'Mobile-submitted application',
            'objectives': 'Validate the complete workflow',
            'startDate': '2026-04-01',
            'expectedEndDate': '2026-06-30',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        application_id = response.data['id']
        self.assertEqual(response.data['studentId'], str(self.student.id))
        self.assertEqual(response.data['studentName'], self.student_user.get_full_name() or self.student_user.email)
        self.assertEqual(response.data['studentRegistrationNumber'], self.student.registration_number)

        response = self.client.post(f'/api/v1/applications/{application_id}/submit/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], ApplicationStatus.SUBMITTED)

        self.assertTrue(self.client.login(email='faculty@example.com', password='test-password'))
        response = self.client.get('/api/v1/applications/?status=SUBMITTED&search=End-to-end')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [application_id])
        self.assertEqual(response.data[0]['studentRegistrationNumber'], self.student.registration_number)

        response = self.client.post(
            f'/api/v1/applications/{application_id}/review/',
            {'decision': 'CHANGES_REQUESTED', 'reason': 'Please clarify the learning objectives.'},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], ApplicationStatus.CHANGES_REQUESTED)
        self.assertEqual(response.data['revisionReason'], 'Please clarify the learning objectives.')

        self.client.logout()
        self.sync(self.token)
        response = self.client.get(f'/api/v1/applications/{application_id}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], ApplicationStatus.CHANGES_REQUESTED)
        self.assertEqual(response.data['revisionReason'], 'Please clarify the learning objectives.')

    def test_application_review_requires_reason_and_rejects_invalid_status(self):
        application = Application.objects.create(
            student=self.student, organization=self.organization,
            title='Review validation', start_date='2026-01-01',
            expected_end_date='2026-03-31', status=ApplicationStatus.SUBMITTED,
            submitted_at=timezone.now(),
        )
        self.assertTrue(self.client.login(email='faculty@example.com', password='test-password'))
        response = self.client.post(
            f'/api/v1/applications/{application.id}/review/',
            {'decision': 'REJECTED'}, format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('reason', response.data)
        application.refresh_from_db()
        self.assertEqual(application.status, ApplicationStatus.SUBMITTED)

        response = self.client.post(
            f'/api/v1/applications/{application.id}/review/',
            {'decision': 'REJECTED', 'reason': 'The application does not meet the placement criteria.'},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], ApplicationStatus.REJECTED)
        self.assertEqual(response.data['rejectionReason'], 'The application does not meet the placement criteria.')

        response = self.client.post(
            f'/api/v1/applications/{application.id}/review/',
            {'decision': 'APPROVED'}, format='json',
        )
        self.assertEqual(response.status_code, 409)

    def test_faculty_review_requires_csrf_for_session_authentication(self):
        application = Application.objects.create(
            student=self.student, organization=self.organization,
            title='CSRF-protected review', start_date='2026-01-01',
            expected_end_date='2026-03-31', status=ApplicationStatus.SUBMITTED,
            submitted_at=timezone.now(),
        )
        csrf_client = APIClient(enforce_csrf_checks=True)
        self.assertTrue(csrf_client.login(email='faculty@example.com', password='test-password'))
        csrf_response = csrf_client.get('/api/v1/faculty/session/')
        csrf_token = csrf_response.cookies['csrftoken'].value
        response = csrf_client.post(
            f'/api/v1/applications/{application.id}/review/',
            {'decision': 'APPROVED'}, format='json',
        )
        self.assertEqual(response.status_code, 403)
        response = csrf_client.post(
            f'/api/v1/applications/{application.id}/review/',
            {'decision': 'APPROVED'}, format='json',
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(response.status_code, 200)


class PlacementApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(
            name='Host', organization_type=OrganizationType.PRIVATE_COMPANY,
            physical_address='1 Main Street',
        )
        self.other_organization = Organization.objects.create(
            name='Other Host', organization_type=OrganizationType.NGO,
        )
        self.student_user = User.objects.create_user(
            'student@example.com', password='test-password', role=UserRole.STUDENT,
        )
        self.student = StudentProfile.objects.create(
            user=self.student_user, registration_number='TUK/001',
            department='Surveying', programme='BSc Surveying', year_of_study=3,
        )
        self.other_user = User.objects.create_user(
            'other@example.com', password='test-password', role=UserRole.STUDENT,
        )
        self.other_student = StudentProfile.objects.create(
            user=self.other_user, registration_number='TUK/002',
            department='Planning', programme='BSc Planning', year_of_study=3,
        )
        self.faculty = User.objects.create_user(
            'faculty@example.com', password='test-password',
            role=UserRole.ADMIN, is_staff=True,
        )
        self.token = SyncCredential.issue(self.student_user, 'placement-installation')[1]

    def sync(self):
        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=self.token)

    def make_placement(self, student=None, organization=None, **values):
        defaults = {
            'student': student or self.student,
            'organization': organization or self.organization,
            'title': 'Survey attachment',
            'organization_department': 'Engineering',
            'description': 'Field placement',
            'objectives': 'Build practical experience',
            'start_date': '2026-01-01',
            'expected_end_date': '2026-03-31',
        }
        defaults.update(values)
        return Placement.objects.create(**defaults)

    def test_student_list_and_detail_are_ownership_scoped(self):
        own = self.make_placement()
        other = self.make_placement(student=self.other_student, organization=self.other_organization)
        self.sync()

        response = self.client.get('/api/v1/placements/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [str(own.id)])

        response = self.client.get(f'/api/v1/placements/{other.id}/')
        self.assertEqual(response.status_code, 404)
        response = self.client.patch(
            f'/api/v1/placements/{other.id}/', {'title': 'Tampered'}, format='json',
        )
        self.assertEqual(response.status_code, 404)
        other.refresh_from_db()
        self.assertEqual(other.title, 'Survey attachment')

    def test_student_cannot_change_placement_owner_or_review_fields(self):
        placement = self.make_placement()
        self.sync()
        response = self.client.patch(
            f'/api/v1/placements/{placement.id}/',
            {'studentId': str(self.other_student.id)}, format='json',
        )
        self.assertEqual(response.status_code, 400)
        response = self.client.patch(
            f'/api/v1/placements/{placement.id}/',
            {'status': PlacementStatus.ACTIVE, 'approvalStatus': ApprovalStatus.APPROVED},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_student_can_edit_mobile_fields_on_active_placement(self):
        placement = self.make_placement(
            status=PlacementStatus.ACTIVE,
            approval_status=ApprovalStatus.APPROVED,
            activated_at=timezone.now(),
        )
        self.sync()
        response = self.client.patch(
            f'/api/v1/placements/{placement.id}/', {
                'organizationName': 'Updated Host',
                'organizationAddress': '2 New Street',
                'organizationDepartment': 'Planning',
                'title': 'Updated attachment',
                'startDate': '2026-02-01',
                'expectedEndDate': '2026-04-30',
                'description': 'Updated details',
            }, format='json',
        )
        self.assertEqual(response.status_code, 200)
        placement.refresh_from_db()
        self.assertEqual(placement.status, PlacementStatus.ACTIVE)
        self.assertEqual(placement.title, 'Updated attachment')
        self.assertEqual(placement.organization.name, 'Updated Host')
        self.assertEqual(placement.organization.physical_address, '2 New Street')

    def test_faculty_can_list_filter_and_retrieve_placements_by_session(self):
        approved = self.make_placement(
            organization=self.other_organization,
            status=PlacementStatus.APPROVED,
            approval_status=ApprovalStatus.APPROVED,
        )
        self.make_placement(student=self.other_student, status=PlacementStatus.PENDING_SETUP)
        self.assertTrue(self.client.login(email='faculty@example.com', password='test-password'))

        response = self.client.get('/api/v1/faculty/placements/?status=APPROVED&organizationId=' + str(self.other_organization.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [str(approved.id)])
        response = self.client.get(f'/api/v1/placements/{approved.id}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(str(response.data['id']), str(approved.id))

    def test_faculty_can_approve_pending_placement_through_session(self):
        placement = self.make_placement()
        self.assertTrue(self.client.login(email='faculty@example.com', password='test-password'))
        response = self.client.post(
            f'/api/v1/placements/{placement.id}/review/', {'decision': 'APPROVED'}, format='json',
        )
        self.assertEqual(response.status_code, 200)
        placement.refresh_from_db()
        self.assertEqual(placement.status, PlacementStatus.APPROVED)
        self.assertEqual(placement.approval_status, ApprovalStatus.APPROVED)


class SupervisorAssignmentApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(
            name='Host', organization_type=OrganizationType.PRIVATE_COMPANY,
        )
        self.other_organization = Organization.objects.create(
            name='Other Host', organization_type=OrganizationType.NGO,
        )
        self.student_user = User.objects.create_user(
            'student@example.com', password='test-password', role=UserRole.STUDENT,
        )
        self.student = StudentProfile.objects.create(
            user=self.student_user, registration_number='TUK/001',
            department='Surveying', programme='BSc Surveying', year_of_study=3,
        )
        self.other_user = User.objects.create_user(
            'other@example.com', password='test-password', role=UserRole.STUDENT,
        )
        self.other_student = StudentProfile.objects.create(
            user=self.other_user, registration_number='TUK/002',
            department='Planning', programme='BSc Planning', year_of_study=3,
        )
        self.faculty = User.objects.create_user(
            'faculty@example.com', password='test-password',
            role=UserRole.ADMIN, is_staff=True,
        )
        self.industry = User.objects.create_user(
            'industry@example.com', password='test-password',
            role=UserRole.INDUSTRY_SUPERVISOR, first_name='Industry', last_name='Supervisor',
        )
        self.other_industry = User.objects.create_user(
            'other-industry@example.com', password='test-password',
            role=UserRole.INDUSTRY_SUPERVISOR,
        )
        self.academic = User.objects.create_user(
            'academic@example.com', password='test-password',
            role=UserRole.ACADEMIC_SUPERVISOR,
        )
        OrganizationSupervisor.objects.create(
            organization=self.organization, user=self.industry, job_title='Site lead',
        )
        OrganizationSupervisor.objects.create(
            organization=self.other_organization, user=self.other_industry,
        )
        self.placement = Placement.objects.create(
            student=self.student, organization=self.organization, title='Attachment',
            start_date='2026-01-01', expected_end_date='2026-03-31',
            status=PlacementStatus.APPROVED, approval_status=ApprovalStatus.APPROVED,
        )
        self.other_placement = Placement.objects.create(
            student=self.other_student, organization=self.other_organization,
            title='Other attachment', start_date='2026-01-01', expected_end_date='2026-03-31',
            status=PlacementStatus.APPROVED, approval_status=ApprovalStatus.APPROVED,
        )
        self.assignment = SupervisorAssignment.objects.create(
            placement=self.placement, supervisor=self.industry,
            supervisor_type=SupervisorType.INDUSTRY, assigned_at=timezone.now(),
            is_primary=True,
        )
        self.other_assignment = SupervisorAssignment.objects.create(
            placement=self.other_placement, supervisor=self.other_industry,
            supervisor_type=SupervisorType.INDUSTRY, assigned_at=timezone.now(),
        )
        self.token = SyncCredential.issue(self.student_user, 'supervisor-installation')[1]

    def test_student_sees_only_own_placement_supervisors(self):
        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=self.token)
        response = self.client.get(f'/api/v1/placements/{self.placement.id}/supervisors/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [str(self.assignment.id)])
        self.assertEqual(response.data[0]['supervisorName'], 'Industry Supervisor')

        response = self.client.get(f'/api/v1/placements/{self.other_placement.id}/supervisors/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_student_cannot_create_or_modify_assignments(self):
        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=self.token)
        response = self.client.post('/api/v1/faculty/supervisors/', {
            'placementId': str(self.placement.id), 'supervisorId': str(self.academic.id),
            'supervisorType': SupervisorType.ACADEMIC, 'assignedAt': '2026-01-01T10:00:00Z',
        }, format='json')
        self.assertEqual(response.status_code, 403)
        response = self.client.patch(
            f'/api/v1/faculty/supervisors/{self.assignment.id}/',
            {'supervisorId': str(self.academic.id)}, format='json',
        )
        self.assertEqual(response.status_code, 403)

    def test_faculty_can_list_filter_retrieve_and_create_assignments(self):
        self.assertTrue(self.client.login(email='faculty@example.com', password='test-password'))
        response = self.client.get(
            f'/api/v1/faculty/supervisors/?studentId={self.student.id}&placementId={self.placement.id}&organizationId={self.organization.id}&supervisorId={self.industry.id}',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [str(self.assignment.id)])
        response = self.client.get(f'/api/v1/faculty/supervisors/{self.assignment.id}/')
        self.assertEqual(response.status_code, 200)

        response = self.client.post('/api/v1/faculty/supervisors/', {
            'placementId': str(self.placement.id), 'supervisorId': str(self.academic.id),
            'supervisorType': SupervisorType.ACADEMIC, 'assignedAt': '2026-01-02T10:00:00Z',
            'isPrimary': True,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['supervisorType'], SupervisorType.ACADEMIC)

    def test_invalid_relationship_and_assignment_dates_are_rejected(self):
        self.assertTrue(self.client.login(email='faculty@example.com', password='test-password'))
        response = self.client.post('/api/v1/faculty/supervisors/', {
            'placementId': str(self.placement.id), 'supervisorId': str(self.other_industry.id),
            'supervisorType': SupervisorType.INDUSTRY, 'assignedAt': '2026-01-01T10:00:00Z',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        response = self.client.post('/api/v1/faculty/supervisors/', {
            'placementId': str(self.placement.id), 'supervisorId': str(self.industry.id),
            'supervisorType': SupervisorType.INDUSTRY, 'assignedAt': '2026-02-01T10:00:00Z',
            'endedAt': '2026-01-01T10:00:00Z',
        }, format='json')
        self.assertEqual(response.status_code, 400)

    def test_faculty_can_end_assignment_without_rewriting_history(self):
        self.assertTrue(self.client.login(email='faculty@example.com', password='test-password'))
        response = self.client.patch(
            f'/api/v1/faculty/supervisors/{self.assignment.id}/',
            {'endedAt': '2026-12-01T10:00:00Z', 'isPrimary': False}, format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assignment.refresh_from_db()
        self.assertIsNotNone(self.assignment.ended_at)
        self.assertFalse(self.assignment.is_primary)


class AttendanceApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(
            name='Host', organization_type=OrganizationType.PRIVATE_COMPANY,
        )
        self.other_organization = Organization.objects.create(
            name='Other Host', organization_type=OrganizationType.NGO,
        )
        self.student_user = User.objects.create_user(
            'student@example.com', password='test-password', role=UserRole.STUDENT,
        )
        self.student = StudentProfile.objects.create(
            user=self.student_user, registration_number='TUK/001',
            department='Surveying', programme='BSc Surveying', year_of_study=3,
        )
        self.other_user = User.objects.create_user(
            'other@example.com', password='test-password', role=UserRole.STUDENT,
        )
        self.other_student = StudentProfile.objects.create(
            user=self.other_user, registration_number='TUK/002',
            department='Planning', programme='BSc Planning', year_of_study=3,
        )
        self.faculty = User.objects.create_user(
            'faculty@example.com', password='test-password',
            role=UserRole.ADMIN, is_staff=True,
        )
        self.placement = Placement.objects.create(
            student=self.student, organization=self.organization, title='Attachment',
            start_date='2026-01-01', expected_end_date='2026-03-31',
            status=PlacementStatus.ACTIVE, approval_status=ApprovalStatus.APPROVED,
            activated_at=timezone.now(),
        )
        self.other_placement = Placement.objects.create(
            student=self.other_student, organization=self.other_organization,
            title='Other attachment', start_date='2026-01-01', expected_end_date='2026-03-31',
            status=PlacementStatus.APPROVED, approval_status=ApprovalStatus.APPROVED,
        )
        self.token = SyncCredential.issue(self.student_user, 'attendance-installation')[1]

    def sync(self):
        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=self.token)

    def event_payload(self, event_type=AttendanceEventType.CHECK_IN, **values):
        payload = {
            'placementId': str(self.placement.id),
            'attendanceDate': '2026-02-02',
            'eventType': event_type,
            'occurredAt': '2026-02-02T08:00:00Z',
            'latitude': -1.2921,
            'longitude': 36.8219,
            'accuracyMeters': 20,
            'clientMutationId': 'mutation-' + event_type.lower(),
        }
        payload.update(values)
        return payload

    def test_student_attendance_is_placement_scoped(self):
        own = AttendanceRecord.objects.create(
            placement=self.placement, attendance_date='2026-02-01',
        )
        other = AttendanceRecord.objects.create(
            placement=self.other_placement, attendance_date='2026-02-01',
        )
        self.sync()
        response = self.client.get('/api/v1/attendance/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [str(own.id)])
        response = self.client.get(f'/api/v1/attendance/{other.id}/')
        self.assertEqual(response.status_code, 404)

    def test_check_in_persists_location_quality_and_rejects_duplicate(self):
        self.sync()
        response = self.client.post('/api/v1/attendance/events/', self.event_payload(), format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['accuracyClass'], GPSAccuracyClass.GOOD)
        record = AttendanceRecord.objects.get(placement=self.placement, attendance_date='2026-02-02')
        event = AttendanceEvent.objects.get(attendance_record=record)
        self.assertEqual(event.location.y, -1.2921)
        self.assertEqual(response.data['location']['longitude'], 36.8219)

        response = self.client.post('/api/v1/attendance/events/', self.event_payload(
            clientMutationId='mutation-duplicate', occurredAt='2026-02-02T09:00:00Z',
        ), format='json')
        self.assertEqual(response.status_code, 400)

    def test_checkout_requires_open_checkin_and_returns_hours(self):
        self.sync()
        response = self.client.post('/api/v1/attendance/events/', self.event_payload(
            event_type=AttendanceEventType.CHECK_OUT,
        ), format='json')
        self.assertEqual(response.status_code, 400)

        self.client.post('/api/v1/attendance/events/', self.event_payload())
        response = self.client.post('/api/v1/attendance/events/', self.event_payload(
            event_type=AttendanceEventType.CHECK_OUT,
            occurredAt='2026-02-02T17:00:00Z', accuracyMeters=60,
            clientMutationId='mutation-check_out',
        ), format='json')
        self.assertEqual(response.status_code, 201)
        record = AttendanceRecord.objects.get(placement=self.placement, attendance_date='2026-02-02')
        detail = self.client.get(f'/api/v1/attendance/{record.id}/')
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data['status'], 'PRESENT')
        self.assertEqual(detail.data['hoursWorked'], 9.0)
        self.assertEqual(detail.data['checkOutAccuracyStatus'], GPSAccuracyClass.FAIR)

    def test_student_cannot_submit_for_another_placement(self):
        self.sync()
        response = self.client.post('/api/v1/attendance/events/', self.event_payload(
            placementId=str(self.other_placement.id), clientMutationId='other-placement',
        ), format='json')
        self.assertEqual(response.status_code, 404)

    def test_repeated_checkout_does_not_create_a_second_event_or_credit(self):
        self.sync()
        self.client.post('/api/v1/attendance/events/', self.event_payload())
        checkout = self.event_payload(
            event_type=AttendanceEventType.CHECK_OUT,
            occurredAt='2026-02-02T17:00:00Z',
            clientMutationId='mutation-check_out-once',
        )
        self.assertEqual(self.client.post('/api/v1/attendance/events/', checkout, format='json').status_code, 201)
        repeated = self.client.post('/api/v1/attendance/events/', {
            **checkout, 'clientMutationId': 'mutation-check_out-twice',
        }, format='json')
        self.assertEqual(repeated.status_code, 400)
        record = AttendanceRecord.objects.get(placement=self.placement, attendance_date='2026-02-02')
        self.assertEqual(record.events.filter(event_type=AttendanceEventType.CHECK_OUT).count(), 1)

    def test_gps_boundaries_and_accuracy_validation(self):
        self.sync()
        for (accuracy, expected, attendance_date) in (
            (20, 'GOOD', '2026-02-10'),
            (20.01, 'FAIR', '2026-02-11'),
            (60, 'FAIR', '2026-02-12'),
            (60.01, 'POOR', '2026-02-13'),
        ):
            response = self.client.post('/api/v1/attendance/events/', self.event_payload(
                accuracyMeters=accuracy, clientMutationId=f'accuracy-{accuracy}',
                attendanceDate=attendance_date,
            ), format='json')
            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.data['accuracyClass'], expected)
        response = self.client.post('/api/v1/attendance/events/', self.event_payload(
            latitude=91, clientMutationId='invalid-latitude',
        ), format='json')
        self.assertEqual(response.status_code, 400)
        response = self.client.post('/api/v1/attendance/events/', self.event_payload(
            accuracyMeters=-1, clientMutationId='negative-accuracy',
        ), format='json')
        self.assertEqual(response.status_code, 400)

    def test_faculty_can_filter_and_retrieve_attendance_by_session(self):
        record = AttendanceRecord.objects.create(
            placement=self.placement, attendance_date='2026-02-03', status='PRESENT',
        )
        self.assertTrue(self.client.login(email='faculty@example.com', password='test-password'))
        response = self.client.get(
            f'/api/v1/faculty/attendance/?studentId={self.student.id}&placementId={self.placement.id}&organizationId={self.organization.id}&attendanceDate=2026-02-03&status=PRESENT',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [str(record.id)])
        response = self.client.get(f'/api/v1/faculty/attendance/{record.id}/')
        self.assertEqual(response.status_code, 200)


class LogbookApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(
            name='Host', organization_type=OrganizationType.PRIVATE_COMPANY,
        )
        self.other_organization = Organization.objects.create(
            name='Other Host', organization_type=OrganizationType.NGO,
        )
        self.student_user = User.objects.create_user(
            'student@example.com', password='test-password', role=UserRole.STUDENT,
        )
        self.student = StudentProfile.objects.create(
            user=self.student_user, registration_number='TUK/001',
            department='Surveying', programme='BSc Surveying', year_of_study=3,
        )
        self.other_user = User.objects.create_user(
            'other@example.com', password='test-password', role=UserRole.STUDENT,
        )
        self.other_student = StudentProfile.objects.create(
            user=self.other_user, registration_number='TUK/002',
            department='Planning', programme='BSc Planning', year_of_study=3,
        )
        self.faculty = User.objects.create_user(
            'faculty@example.com', password='test-password',
            role=UserRole.ADMIN, is_staff=True,
        )
        self.placement = Placement.objects.create(
            student=self.student, organization=self.organization, title='Attachment',
            start_date='2026-01-01', expected_end_date='2026-03-31',
            status=PlacementStatus.ACTIVE, approval_status=ApprovalStatus.APPROVED,
            activated_at=timezone.now(),
        )
        self.other_placement = Placement.objects.create(
            student=self.other_student, organization=self.other_organization,
            title='Other attachment', start_date='2026-01-01', expected_end_date='2026-03-31',
            status=PlacementStatus.APPROVED, approval_status=ApprovalStatus.APPROVED,
        )
        self.token = SyncCredential.issue(self.student_user, 'logbook-installation')[1]

    def sync(self):
        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=self.token)

    def logbook_payload(self, **values):
        payload = {
            'entryType': EntryType.DAILY,
            'periodStart': '2026-02-02',
            'periodEnd': '2026-02-02',
            'title': 'Survey day',
            'description': 'Completed field work',
            'tasksPerformed': 'Collected and cleaned survey points',
            'skillsAcquired': 'Quality control',
            'toolsSoftwareUsed': 'QGIS',
            'challenges': 'Weather delay',
            'solutions': 'Adjusted schedule',
            'hoursWorked': '7.50',
        }
        payload.update(values)
        return payload

    def test_student_can_create_edit_and_submit_draft(self):
        self.sync()
        response = self.client.post('/api/v1/logbooks/', self.logbook_payload(), format='json')
        self.assertEqual(response.status_code, 201)
        entry_id = response.data['id']
        self.assertEqual(response.data['status'], LogbookStatus.DRAFT)
        self.assertEqual(str(response.data['placementId']), str(self.placement.id))

        response = self.client.patch(
            f'/api/v1/logbooks/{entry_id}/', {'description': 'Updated field work'}, format='json',
        )
        self.assertEqual(response.status_code, 200)
        response = self.client.post(f'/api/v1/logbooks/{entry_id}/submit/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], LogbookStatus.SUBMITTED)

    def test_duplicate_period_returns_conflict_instead_of_server_error(self):
        self.sync()
        first = self.client.post('/api/v1/logbooks/', self.logbook_payload(), format='json')
        self.assertEqual(first.status_code, 201)
        duplicate = self.client.post('/api/v1/logbooks/', self.logbook_payload(title='Duplicate'), format='json')
        self.assertEqual(duplicate.status_code, 409)
        self.assertIn('already exists', duplicate.data['detail'])

    def test_student_logbooks_are_ownership_scoped_and_placement_is_not_writable(self):
        own = LogbookEntry.objects.create(
            placement=self.placement, entry_type=EntryType.DAILY,
            period_start='2026-02-03', period_end='2026-02-03', tasks_performed='Own work',
        )
        other = LogbookEntry.objects.create(
            placement=self.other_placement, entry_type=EntryType.DAILY,
            period_start='2026-02-03', period_end='2026-02-03', tasks_performed='Other work',
        )
        self.sync()
        response = self.client.get('/api/v1/logbooks/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [str(own.id)])
        response = self.client.get(f'/api/v1/logbooks/{other.id}/')
        self.assertEqual(response.status_code, 404)
        response = self.client.patch(
            f'/api/v1/logbooks/{own.id}/', {'placementId': str(self.other_placement.id)}, format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_student_cannot_edit_submitted_or_set_review_fields(self):
        entry = LogbookEntry.objects.create(
            placement=self.placement, entry_type=EntryType.DAILY,
            period_start='2026-02-04', period_end='2026-02-04', tasks_performed='Submitted work',
            status=LogbookStatus.SUBMITTED, submitted_at=timezone.now(),
        )
        self.sync()
        response = self.client.patch(
            f'/api/v1/logbooks/{entry.id}/', {'tasksPerformed': 'Tampered'}, format='json',
        )
        self.assertEqual(response.status_code, 409)
        draft = LogbookEntry.objects.create(
            placement=self.placement, entry_type=EntryType.DAILY,
            period_start='2026-02-05', period_end='2026-02-05', tasks_performed='Draft work',
        )
        response = self.client.patch(
            f'/api/v1/logbooks/{draft.id}/', {'status': LogbookStatus.APPROVED}, format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_revision_required_can_be_corrected_and_resubmitted(self):
        entry = LogbookEntry.objects.create(
            placement=self.placement, entry_type=EntryType.DAILY,
            period_start='2026-02-06', period_end='2026-02-06', tasks_performed='Corrected work',
            status=LogbookStatus.REVISION_REQUIRED, revision_notes='Add more detail',
        )
        self.sync()
        response = self.client.patch(
            f'/api/v1/logbooks/{entry.id}/', {'description': 'Added detail'}, format='json',
        )
        self.assertEqual(response.status_code, 200)
        response = self.client.post(f'/api/v1/logbooks/{entry.id}/submit/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], LogbookStatus.RESUBMITTED)

    def test_faculty_can_filter_retrieve_and_review_logbooks(self):
        entry = LogbookEntry.objects.create(
            placement=self.placement, entry_type=EntryType.DAILY,
            period_start='2026-02-07', period_end='2026-02-07', tasks_performed='Submitted work',
            status=LogbookStatus.SUBMITTED, submitted_at=timezone.now(),
        )
        self.assertTrue(self.client.login(email='faculty@example.com', password='test-password'))
        response = self.client.get(
            f'/api/v1/faculty/logbooks/?studentId={self.student.id}&placementId={self.placement.id}&organizationId={self.organization.id}&status=SUBMITTED&periodStart=2026-02-07',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [str(entry.id)])
        response = self.client.get(f'/api/v1/logbooks/{entry.id}/')
        self.assertEqual(response.status_code, 200)
        response = self.client.post(f'/api/v1/faculty/logbooks/{entry.id}/review/', {
            'decision': LogbookStatus.REVISION_REQUIRED,
            'revisionNotes': 'Please add learning outcomes',
            'reviewerComments': 'Needs more detail',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], LogbookStatus.REVISION_REQUIRED)
        self.assertEqual(response.data['reviewerComments'], 'Needs more detail')

    def test_faculty_can_approve_submitted_logbook(self):
        entry = LogbookEntry.objects.create(
            placement=self.placement, entry_type=EntryType.WEEKLY,
            period_start='2026-02-09', period_end='2026-02-15', tasks_performed='Weekly work',
            status=LogbookStatus.SUBMITTED, submitted_at=timezone.now(),
        )
        self.assertTrue(self.client.login(email='faculty@example.com', password='test-password'))
        response = self.client.post(f'/api/v1/faculty/logbooks/{entry.id}/review/', {
            'decision': LogbookStatus.APPROVED, 'reviewerComments': 'Approved',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], LogbookStatus.APPROVED)


class DocumentApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(name='Host', organization_type=OrganizationType.PRIVATE_COMPANY)
        self.other_organization = Organization.objects.create(name='Other Host', organization_type=OrganizationType.NGO)
        self.student_user = User.objects.create_user('student@example.com', password='test-password', role=UserRole.STUDENT)
        self.student = StudentProfile.objects.create(user=self.student_user, registration_number='TUK/001', department='Surveying', programme='BSc Surveying', year_of_study=3)
        self.other_user = User.objects.create_user('other@example.com', password='test-password', role=UserRole.STUDENT)
        self.other_student = StudentProfile.objects.create(user=self.other_user, registration_number='TUK/002', department='Planning', programme='BSc Planning', year_of_study=3)
        self.faculty = User.objects.create_user('faculty@example.com', password='test-password', role=UserRole.ADMIN, is_staff=True)
        self.placement = Placement.objects.create(student=self.student, organization=self.organization, title='Attachment', start_date='2026-01-01', expected_end_date='2026-03-31', status=PlacementStatus.ACTIVE, approval_status=ApprovalStatus.APPROVED, activated_at=timezone.now())
        self.other_placement = Placement.objects.create(student=self.other_student, organization=self.other_organization, title='Other attachment', start_date='2026-01-01', expected_end_date='2026-03-31', status=PlacementStatus.APPROVED, approval_status=ApprovalStatus.APPROVED)
        self.token = SyncCredential.issue(self.student_user, 'document-installation')[1]

    def sync(self):
        self.client.credentials(HTTP_X_IBL_SYNC_TOKEN=self.token)

    def pdf(self, name='placement letter.pdf', content=b'%PDF-1.7\nIBL document'):
        return SimpleUploadedFile(name, content, content_type='application/pdf')

    def upload(self, **values):
        data = {'documentType': 'PLACEMENT_LETTER', 'title': 'Placement letter', 'file': self.pdf()}
        data.update(values)
        return self.client.post('/api/v1/documents/', data, format='multipart')

    def test_student_uploads_lists_retrieves_and_downloads_own_document(self):
        self.sync()
        response = self.upload()
        self.assertEqual(response.status_code, 201)
        document_id = response.data['id']
        self.assertEqual(response.data['originalFilename'], 'placement_letter.pdf')
        response = self.client.get('/api/v1/documents/')
        self.assertEqual([item['id'] for item in response.data], [document_id])
        response = self.client.get(f'/api/v1/documents/{document_id}/download/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')

    def test_student_cannot_access_other_document_or_attach_other_placement(self):
        document = PlacementDocument.objects.create(placement=self.other_placement, document_type='IDENTIFICATION', title='ID', original_filename='id.pdf', mime_type='application/pdf', file_size=20, file=self.pdf('other.pdf'), uploaded_by=self.other_user)
        self.sync()
        self.assertEqual(self.client.get(f'/api/v1/documents/{document.id}/').status_code, 404)
        self.assertEqual(self.client.get(f'/api/v1/documents/{document.id}/download/').status_code, 404)
        response = self.client.post('/api/v1/documents/', {'documentType': 'IDENTIFICATION', 'placementId': str(self.other_placement.id), 'file': self.pdf()}, format='multipart')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(str(response.data['placementId']), str(self.placement.id))

    def test_upload_rejects_missing_empty_unsupported_mismatched_and_oversized_files(self):
        self.sync()
        self.assertEqual(self.client.post('/api/v1/documents/', {'documentType': 'OTHER'}, format='multipart').status_code, 400)
        self.assertEqual(self.upload(file=SimpleUploadedFile('empty.pdf', b'', content_type='application/pdf')).status_code, 415)
        self.assertEqual(self.upload(file=SimpleUploadedFile('script.exe', b'MZ executable', content_type='application/octet-stream')).status_code, 415)
        self.assertEqual(self.upload(file=SimpleUploadedFile('fake.pdf', b'not a pdf', content_type='application/pdf')).status_code, 415)
        self.assertEqual(self.upload(file=SimpleUploadedFile('large.pdf', b'%PDF' + b'x' * (10 * 1024 * 1024), content_type='application/pdf')).status_code, 415)

    def test_student_can_replace_and_faculty_can_filter_review_and_download(self):
        self.sync()
        document_id = self.upload(documentType='INSURANCE').data['id']
        response = self.client.post(f'/api/v1/documents/{document_id}/replace/', {'file': self.pdf('replacement.pdf')}, format='multipart')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['originalFilename'], 'replacement.pdf')
        self.assertEqual(self.client.patch(f'/api/v1/documents/{document_id}/', {'status': 'APPROVED'}, format='json').status_code, 405)
        self.assertTrue(self.client.login(email='faculty@example.com', password='test-password'))
        response = self.client.get(f'/api/v1/faculty/documents/?studentId={self.student.id}&placementId={self.placement.id}&organizationId={self.organization.id}&documentType=INSURANCE&status=UPLOADED')
        self.assertEqual(response.status_code, 200)
        response = self.client.get(f'/api/v1/documents/{document_id}/download/')
        self.assertEqual(response.status_code, 200)
        response = self.client.post(f'/api/v1/faculty/documents/{document_id}/review/', {'decision': 'APPROVED'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], PlacementDocumentStatus.APPROVED)
