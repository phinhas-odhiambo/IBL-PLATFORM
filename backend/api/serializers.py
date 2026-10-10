from rest_framework import serializers

from django.contrib.auth.password_validation import validate_password

from apps.accounts.models import User
from apps.attendance.models import (
    AttendanceEvent, AttendanceEventType, AttendanceRecord, GPSAccuracyClass,
)
from apps.logbooks.models import LogbookEntry
from apps.notifications.models import Notification
from apps.organizations.models import Organization
from apps.placements.models import (
    Application, Completion, FinalReport, Placement, PlacementDocument,
)
from apps.students.models import StudentProfile
from apps.supervision.models import SupervisorAssignment
from apps.supervision.models import SupervisionVisit
from apps.assessments.models import Assessment, AssessmentCriterion


class EnrollmentSerializer(serializers.Serializer):
    installationId = serializers.CharField(max_length=128)
    email = serializers.EmailField()
    registrationNumber = serializers.CharField(max_length=64)
    firstName = serializers.CharField(max_length=150, required=False, allow_blank=True)
    lastName = serializers.CharField(max_length=150, required=False, allow_blank=True)
    phoneNumber = serializers.CharField(max_length=32, required=False, allow_blank=True)
    department = serializers.CharField(max_length=255)
    programme = serializers.CharField(max_length=255)
    yearOfStudy = serializers.IntegerField(min_value=1)


class StudentLoginSerializer(serializers.Serializer):
    installationId = serializers.CharField(max_length=128)
    email = serializers.EmailField()
    registrationNumber = serializers.CharField(max_length=64)


class StudentPasswordLoginSerializer(serializers.Serializer):
    installationId = serializers.CharField(max_length=128)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class StudentRegistrationSerializer(serializers.Serializer):
    installationId = serializers.CharField(max_length=128)
    fullName = serializers.CharField(max_length=255)
    registrationNumber = serializers.CharField(max_length=64)
    email = serializers.EmailField()
    phoneNumber = serializers.CharField(max_length=32)
    department = serializers.CharField(max_length=255)
    programme = serializers.CharField(max_length=255)
    yearOfStudy = serializers.IntegerField(min_value=1)
    password = serializers.CharField(write_only=True, min_length=8, trim_whitespace=False)
    passwordConfirmation = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_fullName(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Full name is required.')
        return value

    def validate_email(self, value):
        return value.strip().lower()

    def validate_registrationNumber(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Registration number is required.')
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['passwordConfirmation']:
            raise serializers.ValidationError({'passwordConfirmation': 'Passwords do not match.'})
        validate_password(attrs['password'])
        return attrs


class FacultyAccountCreateSerializer(serializers.Serializer):
    fullName = serializers.CharField(max_length=255, trim_whitespace=True)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=32, trim_whitespace=True)
    password = serializers.CharField(write_only=True, min_length=8, style={'input_type': 'password'})
    passwordConfirmation = serializers.CharField(write_only=True, style={'input_type': 'password'})

    def validate_fullName(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Full name is required.')
        return value

    def validate_email(self, value):
        return value.strip().lower()

    def validate_phone(self, value):
        value = value.strip()
        if len(''.join(character for character in value if character.isdigit())) < 7:
            raise serializers.ValidationError('Enter a valid phone number.')
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['passwordConfirmation']:
            raise serializers.ValidationError({'passwordConfirmation': 'Passwords do not match.'})
        validate_password(attrs['password'])
        return attrs


class StudentSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source='user.email', read_only=True)
    fullName = serializers.SerializerMethodField()
    registrationNumber = serializers.CharField(source='registration_number', read_only=True)
    phoneNumber = serializers.CharField(source='phone_number')
    yearOfStudy = serializers.IntegerField(source='year_of_study')

    class Meta:
        model = StudentProfile
        fields = ['id', 'fullName', 'email', 'registrationNumber', 'phoneNumber',
                  'department', 'programme', 'yearOfStudy', 'academic_status']
        read_only_fields = ['id', 'fullName', 'email', 'registrationNumber', 'academic_status']

    def get_fullName(self, obj):
        return obj.user.get_full_name()


class OrganizationSerializer(serializers.ModelSerializer):
    organizationType = serializers.CharField(source='organization_type')
    phone = serializers.CharField(source='phone_number')
    townCity = serializers.CharField(source='town_city')
    location = serializers.SerializerMethodField()

    class Meta:
        model = Organization
        fields = ['id', 'name', 'organizationType', 'registration_number', 'email',
                  'phone', 'website', 'physical_address', 'county', 'townCity',
                  'location', 'is_active']

    def get_location(self, obj):
        if not obj.location:
            return None
        return {'latitude': obj.location.y, 'longitude': obj.location.x}


class PlacementSerializer(serializers.ModelSerializer):
    organization = OrganizationSerializer(read_only=True)
    organizationId = serializers.UUIDField(source='organization_id', read_only=True)
    organizationName = serializers.CharField(source='organization.name', read_only=True)
    organizationAddress = serializers.CharField(source='organization.physical_address', read_only=True)
    startDate = serializers.DateField(source='start_date')
    expectedEndDate = serializers.DateField(source='expected_end_date')
    organizationDepartment = serializers.CharField(source='organization_department')
    location = serializers.SerializerMethodField(source='placement_location')

    class Meta:
        model = Placement
        fields = ['id', 'organization', 'organizationId', 'organizationName', 'organizationAddress',
                  'title', 'organizationDepartment', 'description', 'objectives', 'startDate',
                  'expectedEndDate', 'actual_end_date', 'status', 'approval_status', 'location']
        read_only_fields = ['id', 'organization', 'organizationId', 'organizationName',
                            'status', 'approval_status']

    def get_location(self, obj):
        if not obj.placement_location:
            return None
        return {'latitude': obj.placement_location.y, 'longitude': obj.placement_location.x}


class SupervisorAssignmentSerializer(serializers.ModelSerializer):
    placementId = serializers.PrimaryKeyRelatedField(
        source='placement', queryset=Placement.objects.all(),
    )
    supervisorId = serializers.PrimaryKeyRelatedField(
        source='supervisor', queryset=User.objects.all(),
    )
    supervisorType = serializers.CharField(source='supervisor_type')
    assignedAt = serializers.DateTimeField(source='assigned_at')
    endedAt = serializers.DateTimeField(source='ended_at', required=False, allow_null=True)
    isPrimary = serializers.BooleanField(source='is_primary', required=False)
    supervisorName = serializers.SerializerMethodField()
    supervisorEmail = serializers.EmailField(source='supervisor.email', read_only=True)
    supervisorJobTitle = serializers.SerializerMethodField()
    studentId = serializers.UUIDField(source='placement.student_id', read_only=True)
    studentName = serializers.SerializerMethodField()
    organizationId = serializers.UUIDField(source='placement.organization_id', read_only=True)
    organizationName = serializers.CharField(source='placement.organization.name', read_only=True)

    class Meta:
        model = SupervisorAssignment
        fields = [
            'id', 'placementId', 'supervisorId', 'supervisorType', 'assignedAt',
            'endedAt', 'isPrimary', 'supervisorName', 'supervisorEmail',
            'supervisorJobTitle', 'studentId', 'studentName', 'organizationId',
            'organizationName',
        ]
        read_only_fields = [
            'id', 'placementId', 'supervisorName', 'supervisorEmail',
            'supervisorJobTitle', 'studentId', 'studentName', 'organizationId',
            'organizationName',
        ]

    def get_supervisorName(self, obj):
        return obj.supervisor.get_full_name() or obj.supervisor.email

    def get_supervisorJobTitle(self, obj):
        if obj.supervisor_type == 'INDUSTRY':
            role = obj.supervisor.organization_supervisor_roles.filter(
                organization_id=obj.placement.organization_id,
            ).first()
            return role.job_title if role else ''
        return ''

    def get_studentName(self, obj):
        return obj.placement.student.user.get_full_name() or obj.placement.student.user.email

    def validate(self, attrs):
        request = self.context.get('request')
        if request and request.user.role == 'STUDENT':
            raise serializers.ValidationError('Students cannot create or modify supervisor assignments.')
        if self.instance and 'placement' in attrs and attrs['placement'].pk != self.instance.placement_id:
            raise serializers.ValidationError({'placementId': 'Placement ownership cannot be changed.'})
        if self.instance and 'supervisor' in attrs and attrs['supervisor'].pk != self.instance.supervisor_id:
            raise serializers.ValidationError({'supervisorId': 'Supervisor ownership cannot be changed.'})
        return attrs


class SupervisionVisitSerializer(serializers.ModelSerializer):
    placementId = serializers.UUIDField(source='placement_id', read_only=True)
    assignmentId = serializers.UUIDField(source='assignment_id', read_only=True)
    supervisorName = serializers.SerializerMethodField()
    scheduledAt = serializers.DateTimeField(source='scheduled_at')
    visitedAt = serializers.DateTimeField(source='visited_at', required=False, allow_null=True)
    followUpActions = serializers.CharField(source='follow_up_actions')

    class Meta:
        model = SupervisionVisit
        fields = ['id', 'placementId', 'assignmentId', 'supervisorName', 'scheduledAt',
                  'visitedAt', 'status', 'observations', 'issues_identified',
                  'recommendations', 'followUpActions', 'supervisor_notes']
        read_only_fields = ['id', 'placementId', 'assignmentId', 'supervisorName']

    def get_supervisorName(self, obj):
        return obj.assignment.supervisor.get_full_name() or obj.assignment.supervisor.email


class AssessmentSerializer(serializers.ModelSerializer):
    placementId = serializers.UUIDField(source='placement_id', read_only=True)
    assessmentType = serializers.CharField(source='definition.assessment_type', read_only=True)
    assessmentName = serializers.CharField(source='definition.name', read_only=True)
    assessorName = serializers.SerializerMethodField()

    class Meta:
        model = Assessment
        fields = ['id', 'placementId', 'assessmentType', 'assessmentName', 'assessorName',
                  'assessment_date', 'status', 'overall_score', 'overall_grade',
                  'feedback', 'submitted_at', 'completed_at', 'published_at']
        read_only_fields = ['id', 'placementId', 'assessmentType', 'assessmentName',
                            'assessorName', 'status', 'overall_score', 'overall_grade',
                            'feedback', 'submitted_at', 'completed_at', 'published_at']

    def get_assessorName(self, obj):
        return obj.assessor.get_full_name() or obj.assessor.email


class ApplicationSerializer(serializers.ModelSerializer):
    studentId = serializers.UUIDField(source='student_id', read_only=True)
    studentName = serializers.SerializerMethodField()
    studentRegistrationNumber = serializers.CharField(source='student.registration_number', read_only=True)
    studentDepartment = serializers.CharField(source='student.department', read_only=True)
    studentProgramme = serializers.CharField(source='student.programme', read_only=True)
    organizationId = serializers.PrimaryKeyRelatedField(
        source='organization', queryset=Organization.objects.filter(is_active=True),
        required=False, allow_null=True,
    )
    organization = OrganizationSerializer(read_only=True)
    organizationName = serializers.CharField(source='organization.name', read_only=True)
    organizationDepartment = serializers.CharField(source='organization_department', required=False)
    startDate = serializers.DateField(source='start_date')
    expectedEndDate = serializers.DateField(source='expected_end_date')
    submittedAt = serializers.DateTimeField(source='submitted_at', read_only=True)
    revisionReason = serializers.CharField(source='revision_reason', read_only=True)
    rejectionReason = serializers.CharField(source='rejection_reason', read_only=True)

    class Meta:
        model = Application
        fields = [
            'id', 'studentId', 'studentName', 'studentRegistrationNumber',
            'studentDepartment', 'studentProgramme', 'organization', 'organizationId', 'organizationName', 'title',
            'organizationDepartment', 'description', 'objectives', 'startDate',
            'expectedEndDate', 'status', 'submittedAt', 'revisionReason',
            'rejectionReason', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'id', 'organization', 'organizationName', 'status', 'submittedAt',
            'revisionReason', 'rejectionReason', 'created_at', 'updated_at',
        ]

    def get_studentName(self, obj):
        return obj.student.user.get_full_name() or obj.student.user.email


class AttendanceEventSerializer(serializers.ModelSerializer):
    eventType = serializers.CharField(source='event_type')
    occurredAt = serializers.DateTimeField(source='occurred_at')
    accuracyMeters = serializers.DecimalField(source='accuracy_meters', max_digits=8, decimal_places=2)
    accuracyClass = serializers.CharField(source='accuracy_class', read_only=True)
    clientMutationId = serializers.CharField(source='client_mutation_id')
    location = serializers.SerializerMethodField()

    class Meta:
        model = AttendanceEvent
        fields = ['id', 'eventType', 'occurredAt', 'accuracyMeters', 'accuracyClass', 'clientMutationId', 'location']
        read_only_fields = ['id', 'accuracyClass']

    def get_location(self, obj):
        if not obj.location:
            return None
        return {'latitude': obj.location.y, 'longitude': obj.location.x}


class AttendanceEventCreateSerializer(serializers.Serializer):
    placementId = serializers.UUIDField()
    attendanceDate = serializers.DateField()
    eventType = serializers.ChoiceField(choices=AttendanceEventType.choices)
    occurredAt = serializers.DateTimeField(required=False)
    latitude = serializers.FloatField(required=False, allow_null=True)
    longitude = serializers.FloatField(required=False, allow_null=True)
    accuracyMeters = serializers.DecimalField(
        max_digits=8, decimal_places=2, min_value=0, required=False, allow_null=True,
    )
    clientMutationId = serializers.CharField(max_length=128)

    def validate(self, attrs):
        latitude = attrs.get('latitude')
        longitude = attrs.get('longitude')
        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError('Latitude and longitude must be provided together.')
        if latitude is not None and not -90 <= latitude <= 90:
            raise serializers.ValidationError({'latitude': 'Latitude must be between -90 and 90.'})
        if longitude is not None and not -180 <= longitude <= 180:
            raise serializers.ValidationError({'longitude': 'Longitude must be between -180 and 180.'})
        return attrs


class AttendanceSerializer(serializers.ModelSerializer):
    placementId = serializers.UUIDField(source='placement_id', read_only=True)
    studentName = serializers.SerializerMethodField()
    studentRegistrationNumber = serializers.CharField(source='placement.student.registration_number', read_only=True)
    attendanceDate = serializers.DateField(source='attendance_date')
    checkInAt = serializers.DateTimeField(source='check_in_at')
    checkOutAt = serializers.DateTimeField(source='check_out_at')
    hoursWorked = serializers.SerializerMethodField()
    checkInLatitude = serializers.SerializerMethodField()
    checkInLongitude = serializers.SerializerMethodField()
    checkOutLatitude = serializers.SerializerMethodField()
    checkOutLongitude = serializers.SerializerMethodField()
    checkInAccuracyMeters = serializers.DecimalField(source='check_in_accuracy_meters', max_digits=8, decimal_places=2, read_only=True)
    checkOutAccuracyMeters = serializers.DecimalField(source='check_out_accuracy_meters', max_digits=8, decimal_places=2, read_only=True)
    checkInAccuracyStatus = serializers.SerializerMethodField()
    checkOutAccuracyStatus = serializers.SerializerMethodField()
    verificationStatus = serializers.CharField(source='verification_status', read_only=True)
    events = AttendanceEventSerializer(many=True, read_only=True)

    class Meta:
        model = AttendanceRecord
        fields = ['id', 'placementId', 'studentName', 'studentRegistrationNumber', 'attendanceDate', 'checkInAt', 'checkOutAt',
              'checkInLatitude', 'checkInLongitude', 'checkOutLatitude',
              'checkOutLongitude', 'checkInAccuracyMeters', 'checkOutAccuracyMeters',
              'checkInAccuracyStatus', 'checkOutAccuracyStatus', 'status',
              'verificationStatus', 'hoursWorked', 'events']

    def get_studentName(self, obj):
        return obj.placement.student.user.get_full_name() or obj.placement.student.user.email

    def get_hoursWorked(self, obj):
        if not obj.check_in_at or not obj.check_out_at:
            return 0
        return round((obj.check_out_at - obj.check_in_at).total_seconds() / 3600, 2)

    def get_checkInLatitude(self, obj):
        return obj.check_in_location.y if obj.check_in_location else None

    def get_checkInLongitude(self, obj):
        return obj.check_in_location.x if obj.check_in_location else None

    def get_checkOutLatitude(self, obj):
        return obj.check_out_location.y if obj.check_out_location else None

    def get_checkOutLongitude(self, obj):
        return obj.check_out_location.x if obj.check_out_location else None

    def _accuracy_class(self, obj, event_type):
        event = next((item for item in obj.events.all() if item.event_type == event_type), None)
        return event.accuracy_class if event else None

    def get_checkInAccuracyStatus(self, obj):
        return self._accuracy_class(obj, AttendanceEventType.CHECK_IN)

    def get_checkOutAccuracyStatus(self, obj):
        return self._accuracy_class(obj, AttendanceEventType.CHECK_OUT)


class LogbookSerializer(serializers.ModelSerializer):
    placementId = serializers.UUIDField(source='placement_id', read_only=True)
    entryNumber = serializers.IntegerField(read_only=True)
    studentName = serializers.SerializerMethodField()
    studentRegistrationNumber = serializers.CharField(source='placement.student.registration_number', read_only=True)
    periodStart = serializers.DateField(source='period_start')
    periodEnd = serializers.DateField(source='period_end')
    entryType = serializers.CharField(source='entry_type')
    tasksPerformed = serializers.CharField(source='tasks_performed')
    skillsAcquired = serializers.CharField(source='skills_acquired', required=False)
    toolsSoftwareUsed = serializers.CharField(source='tools_software_used', required=False)
    hoursWorked = serializers.DecimalField(source='hours_worked', max_digits=6, decimal_places=2, required=False)
    submittedAt = serializers.DateTimeField(source='submitted_at', read_only=True)
    reviewedBy = serializers.UUIDField(source='reviewed_by_id', read_only=True)
    reviewerComments = serializers.CharField(source='reviewer_comments', read_only=True)
    revisionNotes = serializers.CharField(source='revision_notes', read_only=True)
    reviewedAt = serializers.DateTimeField(source='reviewed_at', read_only=True)

    class Meta:
        model = LogbookEntry
        fields = ['id', 'placementId', 'studentName', 'studentRegistrationNumber', 'entryNumber', 'entryType', 'periodStart', 'periodEnd', 'title', 'description',
                  'tasksPerformed', 'skillsAcquired', 'toolsSoftwareUsed', 'challenges',
                  'solutions', 'hoursWorked', 'status', 'submittedAt', 'reviewedBy',
                  'reviewerComments', 'revisionNotes', 'reviewedAt']
        read_only_fields = [
            'id', 'placementId', 'status', 'submittedAt', 'reviewedBy',
            'reviewerComments', 'revisionNotes', 'reviewedAt',
        ]

    def get_studentName(self, obj):
        return obj.placement.student.user.get_full_name() or obj.placement.student.user.email


class DocumentSerializer(serializers.ModelSerializer):
    placementId = serializers.UUIDField(source='placement_id', read_only=True)
    studentName = serializers.SerializerMethodField()
    studentRegistrationNumber = serializers.CharField(source='placement.student.registration_number', read_only=True)
    documentType = serializers.CharField(source='document_type')
    originalFilename = serializers.CharField(source='original_filename', read_only=True)
    mimeType = serializers.CharField(source='mime_type', read_only=True)
    fileSize = serializers.IntegerField(source='file_size', read_only=True)
    uploadedAt = serializers.DateTimeField(source='uploaded_at', read_only=True)
    reviewerId = serializers.UUIDField(source='reviewer_id', read_only=True)
    reviewNotes = serializers.CharField(source='review_notes', read_only=True)
    reviewedAt = serializers.DateTimeField(source='reviewed_at', read_only=True)

    class Meta:
        model = PlacementDocument
        fields = ['id', 'placementId', 'studentName', 'studentRegistrationNumber', 'documentType', 'title', 'originalFilename', 'mimeType',
                  'fileSize', 'status', 'uploadedAt', 'reviewerId', 'reviewNotes', 'reviewedAt']
        read_only_fields = [
            'id', 'placementId', 'originalFilename', 'mimeType', 'fileSize', 'status',
            'uploadedAt', 'reviewerId', 'reviewNotes', 'reviewedAt',
        ]

    def get_studentName(self, obj):
        return obj.placement.student.user.get_full_name() or obj.placement.student.user.email


class ReportSerializer(serializers.ModelSerializer):
    studentName = serializers.SerializerMethodField()
    studentRegistrationNumber = serializers.CharField(source='placement.student.registration_number', read_only=True)
    placementId = serializers.UUIDField(source='placement_id', read_only=True)
    class Meta:
        model = FinalReport
        fields = ['id', 'placementId', 'studentName', 'studentRegistrationNumber', 'version', 'title', 'summary', 'document_reference', 'status',
                  'submitted_at', 'reviewer_comments', 'revision_notes', 'approved_at']
        read_only_fields = ['id', 'version', 'status', 'submitted_at', 'reviewer_comments',
                            'revision_notes', 'approved_at']

    def get_studentName(self, obj):
        return obj.placement.student.user.get_full_name() or obj.placement.student.user.email


class NotificationSerializer(serializers.ModelSerializer):
    recipientName = serializers.SerializerMethodField()
    recipientRegistrationNumber = serializers.CharField(source='recipient.student_profile.registration_number', read_only=True)
    class Meta:
        model = Notification
        fields = ['id', 'recipientName', 'recipientRegistrationNumber', 'notification_type', 'title', 'message', 'is_read', 'read_at', 'created_at']

    def get_recipientName(self, obj):
        return obj.recipient.get_full_name() or obj.recipient.email


class CompletionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Completion
        fields = ['id', 'status', 'verified_hours', 'attendance_summary', 'logbook_summary',
                  'supervision_summary', 'assessment_summary', 'completion_notes', 'completed_at']
