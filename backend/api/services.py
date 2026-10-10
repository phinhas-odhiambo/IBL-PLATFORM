from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.contrib.auth import authenticate
from django.utils import timezone

from apps.accounts.models import SyncCredential, User, UserRole
from apps.attendance.models import (
    AttendanceEvent, AttendanceEventType, AttendanceRecord, AttendanceStatus,
    GPSAccuracyClass,
)
from apps.organizations.models import Organization, OrganizationType
from apps.students.models import StudentProfile


def accuracy_class(meters):
    if meters is None:
        return None
    meters = Decimal(str(meters))
    if meters <= 20:
        return GPSAccuracyClass.GOOD
    if meters <= 60:
        return GPSAccuracyClass.FAIR
    return GPSAccuracyClass.POOR


@transaction.atomic
def enroll_student(data):
    email = data['email'].strip().lower()
    registration = data['registrationNumber'].strip()
    user = User.objects.filter(email=email).first()
    if user and user.role != UserRole.STUDENT:
        raise ValueError('This email is associated with a non-student account.')
    if user and hasattr(user, 'student_profile'):
        profile = user.student_profile
        if profile.registration_number != registration:
            raise ValueError('Email is already linked to another student.')
    elif StudentProfile.objects.filter(registration_number=registration).exists():
        raise ValueError('Registration number is already linked to another student.')
    else:
        user = user or User(email=email, role=UserRole.STUDENT, is_active=True)
        user.first_name = data.get('firstName', '').strip()
        user.last_name = data.get('lastName', '').strip()
        user.set_unusable_password()
        user.save()
        profile = StudentProfile.objects.create(
            user=user,
            registration_number=registration,
            phone_number=data.get('phoneNumber', ''),
            department=data.get('department', ''),
            programme=data.get('programme', ''),
            year_of_study=data.get('yearOfStudy', 1),
        )
    SyncCredential.objects.filter(
        user=user, installation_id=data['installationId'], revoked_at__isnull=True
    ).update(revoked_at=timezone.now())
    credential, raw = SyncCredential.issue(
        user, data['installationId'], timezone.now() + timedelta(days=180)
    )
    return profile, credential, raw


@transaction.atomic
def login_student(data):
    email = data['email'].strip().lower()
    registration = data['registrationNumber'].strip()
    user = User.objects.filter(email=email, role=UserRole.STUDENT).first()
    if not user or not hasattr(user, 'student_profile'):
        raise ValueError('Invalid student credentials.')
    profile = user.student_profile
    if profile.registration_number != registration:
        raise ValueError('Invalid student credentials.')
    SyncCredential.objects.filter(
        user=user, installation_id=data['installationId'], revoked_at__isnull=True
    ).update(revoked_at=timezone.now())
    credential, raw = SyncCredential.issue(
        user, data['installationId'], timezone.now() + timedelta(days=180)
    )
    return profile, credential, raw


@transaction.atomic
def register_student(data):
    email = data['email'].strip().lower()
    registration = data['registrationNumber'].strip()
    if User.objects.filter(email=email).exists():
        raise ValueError('An account with this email already exists.')
    if StudentProfile.objects.filter(registration_number=registration).exists():
        raise ValueError('Registration number is already linked to another student.')
    name_parts = data['fullName'].strip().split(maxsplit=1)
    user = User.objects.create_user(
        email,
        password=data['password'],
        first_name=name_parts[0],
        last_name=name_parts[1] if len(name_parts) > 1 else '',
        phone_number=data['phoneNumber'].strip(),
        role=UserRole.STUDENT,
    )
    profile = StudentProfile.objects.create(
        user=user,
        registration_number=registration,
        phone_number=data['phoneNumber'].strip(),
        department=data['department'].strip(),
        programme=data['programme'].strip(),
        year_of_study=data['yearOfStudy'],
    )
    credential, raw = SyncCredential.issue(
        user, data['installationId'], timezone.now() + timedelta(days=180)
    )
    return profile, credential, raw


@transaction.atomic
def password_login_student(data):
    email = data['email'].strip().lower()
    user = authenticate(username=email, password=data['password'])
    if not user or user.role != UserRole.STUDENT or not hasattr(user, 'student_profile'):
        raise ValueError('Invalid student email or password.')
    SyncCredential.objects.filter(
        user=user, installation_id=data['installationId'], revoked_at__isnull=True
    ).update(revoked_at=timezone.now())
    credential, raw = SyncCredential.issue(
        user, data['installationId'], timezone.now() + timedelta(days=180)
    )
    return user.student_profile, credential, raw


@transaction.atomic
def record_attendance_event(user, placement, data):
    event_type = data['eventType']
    occurred_at = data.get('occurredAt') or timezone.now()
    event, created = AttendanceEvent.objects.get_or_create(
        client_mutation_id=data['clientMutationId'],
        defaults={
            'attendance_record': AttendanceRecord.objects.get_or_create(
                placement=placement, attendance_date=data['attendanceDate'],
            )[0],
            'event_type': event_type,
            'occurred_at': occurred_at,
            'accuracy_meters': data.get('accuracyMeters'),
            'accuracy_class': accuracy_class(data.get('accuracyMeters')),
            'location': data.get('location'),
            'captured_by': user,
        },
    )
    if not created:
        return event, False
    record = event.attendance_record
    if event_type == AttendanceEventType.CHECK_IN:
        if record.check_in_at:
            raise ValueError('A check-in already exists for this attendance day.')
        record.check_in_at = occurred_at
        record.check_in_accuracy_meters = event.accuracy_meters
        record.check_in_location = data.get('location')
    elif event_type == AttendanceEventType.CHECK_OUT:
        if not record.check_in_at:
            raise ValueError('A valid check-in is required before check-out.')
        if record.check_out_at:
            raise ValueError('A check-out already exists for this attendance day.')
        record.check_out_at = occurred_at
        record.check_out_accuracy_meters = event.accuracy_meters
        record.check_out_location = data.get('location')
        record.status = AttendanceStatus.PRESENT
    record.save(update_fields=[
        'check_in_at', 'check_out_at', 'check_in_accuracy_meters',
        'check_out_accuracy_meters', 'check_in_location', 'check_out_location',
        'status', 'updated_at',
    ])
    return event, True
