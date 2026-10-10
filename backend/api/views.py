from datetime import date, timedelta
from decimal import Decimal
from datetime import date
import os
import re

from django.contrib.auth import authenticate, login, logout
from django.contrib.gis.geos import Point
from django.core.exceptions import ValidationError
from django.db.models import Count, Q, Sum, F, Window
from django.db.models.functions import RowNumber
from django.db import IntegrityError, transaction
from django.http import FileResponse, JsonResponse
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User, UserRole
from apps.attendance.models import AttendanceEvent, AttendanceRecord
from apps.logbooks.models import LogbookEntry, LogbookStatus
from apps.notifications.models import Notification
from apps.organizations.models import Organization
from apps.placements.models import (
    Application, Completion, FinalReport, Placement, PlacementDocument,
    PlacementDocumentStatus, PlacementDocumentType,
)
from apps.students.models import StudentProfile
from apps.supervision.models import SupervisorAssignment
from apps.supervision.models import SupervisionVisit
from apps.assessments.models import Assessment

from .authentication import SyncAuthentication
from .permissions import IsFaculty, IsFacultyOrStudent, IsStudent, is_faculty_user
from .serializers import (
    ApplicationSerializer, AttendanceEventCreateSerializer, AttendanceEventSerializer, AttendanceSerializer,
    CompletionSerializer, DocumentSerializer, EnrollmentSerializer, FacultyAccountCreateSerializer, LogbookSerializer,
    NotificationSerializer, OrganizationSerializer, PlacementSerializer,
    ReportSerializer, StudentLoginSerializer, StudentPasswordLoginSerializer, StudentRegistrationSerializer, StudentSerializer,
    SupervisorAssignmentSerializer,
    SupervisionVisitSerializer, AssessmentSerializer,
)
from .services import enroll_student, login_student, password_login_student, record_attendance_event, register_student


class HealthView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({'status': 'ok', 'service': 'ibl-api', 'time': timezone.now()})


class SyncEnrollView(APIView):
    # Enrollment is the pre-credential bootstrap boundary. Do not let a stale
    # mobile token trigger authentication before AllowAny is evaluated.
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = EnrollmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            profile, credential, token = enroll_student(serializer.validated_data)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_409_CONFLICT)
        return Response({
            'student': StudentSerializer(profile).data,
            'syncToken': token,
            'expiresAt': credential.expires_at,
        }, status=status.HTTP_201_CREATED)


class SyncStudentLoginView(APIView):
    """Issue a mobile sync credential for an existing student identity."""
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = StudentLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            profile, credential, token = login_student(serializer.validated_data)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_401_UNAUTHORIZED)
        return Response({
            'student': StudentSerializer(profile).data,
            'syncToken': token,
            'expiresAt': credential.expires_at,
        })


class StudentPasswordLoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = StudentPasswordLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            profile, credential, token = password_login_student(serializer.validated_data)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_401_UNAUTHORIZED)
        return Response({
            'student': StudentSerializer(profile).data,
            'syncToken': token,
            'expiresAt': credential.expires_at,
        })


class StudentRegistrationView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = StudentRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            profile, credential, token = register_student(serializer.validated_data)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_409_CONFLICT)
        return Response({
            'student': StudentSerializer(profile).data,
            'syncToken': token,
            'expiresAt': credential.expires_at,
        }, status=status.HTTP_201_CREATED)


class SyncRefreshView(APIView):
    authentication_classes = [SyncAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        old = request.auth
        old.revoked_at = timezone.now()
        old.save(update_fields=['revoked_at', 'updated_at'])
        from apps.accounts.models import SyncCredential
        credential, token = SyncCredential.issue(
            request.user, old.installation_id, timezone.now() + timedelta(days=180)
        )
        return Response({'syncToken': token, 'expiresAt': credential.expires_at})


class SyncRevokeView(APIView):
    authentication_classes = [SyncAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        request.auth.revoked_at = timezone.now()
        request.auth.save(update_fields=['revoked_at', 'updated_at'])
        return Response(status=status.HTTP_204_NO_CONTENT)


class StudentMeView(APIView):
    authentication_classes = [SyncAuthentication]
    permission_classes = [IsStudent]

    def get(self, request):
        return Response(StudentSerializer(request.user.student_profile).data)

    def patch(self, request):
        serializer = StudentSerializer(request.user.student_profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ApplicationListCreateView(APIView):
    authentication_classes = [SyncAuthentication, SessionAuthentication]
    permission_classes = [IsFacultyOrStudent]

    def get_queryset(self, request):
        queryset = Application.objects.select_related('student__user', 'organization')
        if request.user.role == 'STUDENT':
            return queryset.filter(student__user=request.user)
        status_filter = request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        search = request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search)
                | Q(student__registration_number__icontains=search)
                | Q(student__user__first_name__icontains=search)
                | Q(student__user__last_name__icontains=search)
            )
        return queryset

    def get(self, request):
        return Response(ApplicationSerializer(self.get_queryset(request)[:100], many=True).data)

    def post(self, request):
        if request.user.role != 'STUDENT':
            return Response({'detail': 'Only students can create applications.'}, status=403)
        serializer = ApplicationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        application = serializer.save(student=request.user.student_profile)
        return Response(ApplicationSerializer(application).data, status=201)


class ApplicationDetailView(APIView):
    authentication_classes = [SyncAuthentication, SessionAuthentication]
    permission_classes = [IsFacultyOrStudent]

    def get_object(self, request, pk):
        queryset = Application.objects.select_related('student__user', 'organization')
        if request.user.role == 'STUDENT':
            queryset = queryset.filter(student__user=request.user)
        return queryset.get(pk=pk)

    def get(self, request, pk):
        try:
            application = self.get_object(request, pk)
        except Application.DoesNotExist:
            return Response({'detail': 'Application not found.'}, status=404)
        return Response(ApplicationSerializer(application).data)

    def patch(self, request, pk):
        try:
            application = self.get_object(request, pk)
        except Application.DoesNotExist:
            return Response({'detail': 'Application not found.'}, status=404)
        if request.user.role != 'STUDENT' or application.status not in {'DRAFT', 'CHANGES_REQUESTED'}:
            return Response({'detail': 'Only draft or revision-requested applications can be edited.'}, status=409)
        serializer = ApplicationSerializer(application, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ApplicationSubmitView(APIView):
    authentication_classes = [SyncAuthentication]
    permission_classes = [IsStudent]

    def post(self, request, pk):
        try:
            application = Application.objects.get(pk=pk, student__user=request.user)
        except Application.DoesNotExist:
            return Response({'detail': 'Application not found.'}, status=404)
        if application.status not in {'DRAFT', 'CHANGES_REQUESTED'}:
            return Response({'detail': 'Only draft or revision-requested applications can be submitted.'}, status=409)
        application.status = 'SUBMITTED'
        application.submitted_at = timezone.now()
        application.revision_reason = ''
        application.save(update_fields=['status', 'submitted_at', 'revision_reason', 'updated_at'])
        return Response(ApplicationSerializer(application).data)


class ApplicationReviewView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsFaculty]

    def post(self, request, pk):
        try:
            application = Application.objects.get(pk=pk)
        except Application.DoesNotExist:
            return Response({'detail': 'Application not found.'}, status=404)
        decision = request.data.get('decision')
        if decision not in {'APPROVED', 'REJECTED', 'CHANGES_REQUESTED'}:
            return Response({'decision': ['Use APPROVED, REJECTED, or CHANGES_REQUESTED.']}, status=400)
        if application.status not in {'SUBMITTED', 'UNDER_REVIEW'}:
            return Response(
                {'detail': 'Only submitted or under-review applications can be reviewed.'},
                status=status.HTTP_409_CONFLICT,
            )
        reason = request.data.get('reason', '')
        reason = reason.strip() if isinstance(reason, str) else ''
        if decision in {'REJECTED', 'CHANGES_REQUESTED'} and not reason:
            return Response({'reason': ['A reason is required for this decision.']}, status=400)
        now = timezone.now()
        application.academic_reviewer = request.user
        application.academic_reviewed_at = now
        if decision == 'APPROVED':
            application.status = 'APPROVED'
            application.final_approved_by = request.user
            application.final_approved_at = now
            if application.organization_id:
                application.organization_decided_by = request.user
                application.organization_decided_at = now
        elif decision == 'REJECTED':
            application.status = 'REJECTED'
            application.rejection_reason = reason
            application.rejected_by = request.user
            application.rejected_at = now
        else:
            application.status = 'CHANGES_REQUESTED'
            application.revision_reason = reason
        application.save()
        return Response(ApplicationSerializer(application).data)


class OrganizationListView(APIView):
    authentication_classes = [SyncAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = Organization.objects.filter(is_active=True)
        return Response(OrganizationSerializer(queryset[:100], many=True).data)


def current_placement(user):
    return Placement.objects.select_related('organization').filter(
        student__user=user, status__in=['ACTIVE', 'APPROVED', 'PENDING_SETUP']
    ).order_by('-start_date').first()


class PlacementCurrentView(APIView):
    authentication_classes = [SyncAuthentication]
    permission_classes = [IsStudent]

    def get(self, request):
        placement = current_placement(request.user)
        # DRF treats Response(None) as an intentionally empty response. That
        # produces no body/content type, which is not a valid JSON API value
        # for a student who has not been assigned a placement yet.
        if placement is None:
            return JsonResponse(None, safe=False)
        return Response(PlacementSerializer(placement).data)


class PlacementSupervisorListView(APIView):
    authentication_classes = [SyncAuthentication, SessionAuthentication]
    permission_classes = [IsFacultyOrStudent]

    def get_queryset(self, request, placement_id):
        queryset = SupervisorAssignment.objects.select_related(
            'supervisor', 'placement__student__user', 'placement__organization',
        ).filter(placement_id=placement_id)
        if request.user.role == 'STUDENT':
            queryset = queryset.filter(placement__student__user=request.user)
        return queryset

    def get(self, request, placement_id):
        return Response(SupervisorAssignmentSerializer(
            self.get_queryset(request, placement_id), many=True,
        ).data)


class StudentSupervisionView(APIView):
    authentication_classes = [SyncAuthentication]
    permission_classes = [IsStudent]

    def get(self, request):
        visits = SupervisionVisit.objects.select_related(
            'assignment__supervisor', 'placement',
        ).filter(placement__student__user=request.user)
        return Response(SupervisionVisitSerializer(visits[:100], many=True).data)


class StudentAssessmentView(APIView):
    authentication_classes = [SyncAuthentication]
    permission_classes = [IsStudent]

    def get(self, request):
        assessments = Assessment.objects.select_related(
            'definition', 'assessor', 'placement',
        ).filter(placement__student__user=request.user)
        return Response(AssessmentSerializer(assessments[:100], many=True).data)


class FacultySupervisionView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsFaculty]

    def get(self, request):
        visits = SupervisionVisit.objects.select_related('assignment__supervisor', 'placement__student__user')
        student_id = request.query_params.get('studentId')
        if student_id:
            visits = visits.filter(placement__student_id=student_id)
        return Response(SupervisionVisitSerializer(visits[:200], many=True).data)


class FacultyAssessmentView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsFaculty]

    def get(self, request):
        assessments = Assessment.objects.select_related('definition', 'assessor', 'placement__student__user')
        student_id = request.query_params.get('studentId')
        if student_id:
            assessments = assessments.filter(placement__student_id=student_id)
        return Response(AssessmentSerializer(assessments[:200], many=True).data)


class FacultySupervisorAssignmentListCreateView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsFaculty]

    def get_queryset(self, request):
        queryset = SupervisorAssignment.objects.select_related(
            'supervisor', 'placement__student__user', 'placement__organization',
        )
        for parameter, field in {
            'studentId': 'placement__student_id',
            'placementId': 'placement_id',
            'organizationId': 'placement__organization_id',
            'supervisorId': 'supervisor_id',
            'supervisorType': 'supervisor_type',
        }.items():
            value = request.query_params.get(parameter)
            if value:
                queryset = queryset.filter(**{field: value})
        return queryset

    def get(self, request):
        return Response(SupervisorAssignmentSerializer(
            self.get_queryset(request)[:200], many=True,
        ).data)

    def post(self, request):
        serializer = SupervisorAssignmentSerializer(
            data=request.data, context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        try:
            assignment = serializer.save()
        except (ValidationError, ValueError) as exc:
            detail = exc.message_dict if isinstance(exc, ValidationError) else str(exc)
            return Response({'detail': detail}, status=400)
        return Response(SupervisorAssignmentSerializer(assignment).data, status=201)


class FacultySupervisorAssignmentDetailView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsFaculty]

    def get_object(self, pk):
        return SupervisorAssignment.objects.select_related(
            'supervisor', 'placement__student__user', 'placement__organization',
        ).get(pk=pk)

    def get(self, request, pk):
        try:
            assignment = self.get_object(pk)
        except SupervisorAssignment.DoesNotExist:
            return Response({'detail': 'Supervisor assignment not found.'}, status=404)
        return Response(SupervisorAssignmentSerializer(assignment).data)

    def patch(self, request, pk):
        try:
            assignment = self.get_object(pk)
        except SupervisorAssignment.DoesNotExist:
            return Response({'detail': 'Supervisor assignment not found.'}, status=404)
        serializer = SupervisorAssignmentSerializer(
            assignment, data=request.data, partial=True, context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        try:
            assignment = serializer.save()
        except ValidationError as exc:
            return Response({'detail': exc.message_dict}, status=400)
        return Response(SupervisorAssignmentSerializer(assignment).data)


class PlacementListView(APIView):
    authentication_classes = [SyncAuthentication, SessionAuthentication]
    permission_classes = [IsFacultyOrStudent]

    def get_queryset(self, request):
        queryset = Placement.objects.select_related('organization', 'student__user')
        if request.user.role == 'STUDENT':
            return queryset.filter(student__user=request.user)
        status_filter = request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        organization_id = request.query_params.get('organizationId')
        if organization_id:
            queryset = queryset.filter(organization_id=organization_id)
        student_id = request.query_params.get('studentId')
        if student_id:
            queryset = queryset.filter(student_id=student_id)
        search = request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search)
                | Q(organization__name__icontains=search)
                | Q(student__registration_number__icontains=search)
                | Q(student__user__first_name__icontains=search)
                | Q(student__user__last_name__icontains=search)
            )
        return queryset

    def get(self, request):
        return Response(PlacementSerializer(self.get_queryset(request)[:100], many=True).data)

    def post(self, request):
        if request.user.role != 'STUDENT':
            return Response({'detail': 'Only students can create placement records.'}, status=403)
        required = ['organizationName', 'title', 'organizationDepartment', 'startDate', 'expectedEndDate']
        missing = [field for field in required if not str(request.data.get(field) or '').strip()]
        if missing:
            return Response({field: ['This field is required.'] for field in missing}, status=400)
        try:
            start_date = date.fromisoformat(str(request.data['startDate']))
            end_date = date.fromisoformat(str(request.data['expectedEndDate']))
        except ValueError:
            return Response({'detail': 'Dates must use YYYY-MM-DD format.'}, status=400)
        if end_date < start_date:
            return Response({'expectedEndDate': ['End date cannot be before start date.']}, status=400)
        if Placement.objects.filter(student=request.user.student_profile, status__in=['PENDING_SETUP', 'APPROVED', 'ACTIVE']).exists():
            return Response({'detail': 'A current placement already exists. Update that placement instead.'}, status=409)
        with transaction.atomic():
            organization, _ = Organization.objects.get_or_create(
                name=str(request.data['organizationName']).strip(),
                defaults={'organization_type': 'OTHER'},
            )
            if request.data.get('organizationAddress') is not None:
                organization.physical_address = str(request.data['organizationAddress']).strip()
                organization.save(update_fields=['physical_address', 'updated_at'])
            placement = Placement.objects.create(
                student=request.user.student_profile,
                organization=organization,
                title=str(request.data['title']).strip(),
                organization_department=str(request.data['organizationDepartment']).strip(),
                description=str(request.data.get('description') or '').strip(),
                objectives=str(request.data.get('objectives') or '').strip(),
                start_date=start_date,
                expected_end_date=end_date,
            )
        return Response(PlacementSerializer(placement).data, status=201)


class PlacementDetailView(APIView):
    authentication_classes = [SyncAuthentication, SessionAuthentication]
    permission_classes = [IsFacultyOrStudent]

    def get_object(self, request, pk):
        queryset = Placement.objects.select_related('organization', 'student__user')
        if request.user.role == 'STUDENT':
            queryset = queryset.filter(student__user=request.user)
        return queryset.get(pk=pk)

    def get(self, request, pk):
        try:
            return Response(PlacementSerializer(self.get_object(request, pk)).data)
        except Placement.DoesNotExist:
            return Response({'detail': 'Placement not found.'}, status=404)

    def patch(self, request, pk):
        if request.user.role != 'STUDENT':
            return Response({'detail': 'Placement review fields must use the faculty review workflow.'}, status=403)
        try:
            placement = self.get_object(request, pk)
        except Placement.DoesNotExist:
            return Response({'detail': 'Placement not found.'}, status=404)
        faculty_fields = {
            'student', 'studentId', 'application', 'applicationId', 'status',
            'approvalStatus', 'approvedBy', 'approvedAt', 'activatedAt',
            'suspendedAt', 'cancellationReason', 'academicSupervisor',
            'industrySupervisor',
        }
        forbidden = faculty_fields.intersection(request.data)
        if forbidden:
            return Response(
                {'detail': 'Placement lifecycle and review fields are read-only for students.', 'fields': sorted(forbidden)},
                status=400,
            )
        try:
            with transaction.atomic():
                org_data = request.data.get('organization')
                org_name = request.data.get('organizationName')
                if isinstance(org_data, str):
                    org_name = org_name or org_data
                elif isinstance(org_data, dict):
                    org_name = org_name or org_data.get('name')
                organization_id = request.data.get('organizationId')
                if organization_id:
                    organization = Organization.objects.get(id=organization_id, is_active=True)
                    placement.organization = organization
                elif org_name:
                    organization, _ = Organization.objects.get_or_create(
                        name=org_name.strip(),
                        defaults={'organization_type': 'OTHER'},
                    )
                    placement.organization = organization
                if request.data.get('organizationAddress') is not None:
                    organization = placement.organization
                    organization.physical_address = request.data['organizationAddress']
                    organization.save(update_fields=['physical_address', 'updated_at'])
                mutable = {
                    'title': 'title', 'organizationDepartment': 'organization_department',
                    'description': 'description', 'objectives': 'objectives',
                    'startDate': 'start_date', 'expectedEndDate': 'expected_end_date',
                }
                for incoming, field in mutable.items():
                    if incoming in request.data:
                        setattr(placement, field, request.data[incoming])
                placement.save()
        except (Organization.DoesNotExist, ValidationError, ValueError) as exc:
            detail = exc.message_dict if isinstance(exc, ValidationError) else str(exc)
            return Response({'detail': detail}, status=400)
        return Response(PlacementSerializer(placement).data)


class FacultyPlacementReviewView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsFaculty]

    def post(self, request, pk):
        try:
            placement = Placement.objects.get(pk=pk)
        except Placement.DoesNotExist:
            return Response({'detail': 'Placement not found.'}, status=404)
        decision = request.data.get('decision')
        if decision not in {'APPROVED', 'REJECTED'}:
            return Response({'decision': ['Use APPROVED or REJECTED.']}, status=400)
        placement.approval_status = decision
        placement.approved_by = request.user if decision == 'APPROVED' else None
        placement.approved_at = timezone.now() if decision == 'APPROVED' else None
        if decision == 'APPROVED' and placement.status == 'PENDING_SETUP':
            placement.status = 'APPROVED'
        if decision == 'REJECTED':
            placement.cancellation_reason = request.data.get('reason', '').strip()
        try:
            placement.save()
        except ValidationError as exc:
            return Response({'detail': exc.message_dict}, status=400)
        return Response(PlacementSerializer(placement).data)


class AttendanceListView(APIView):
    authentication_classes = [SyncAuthentication, SessionAuthentication]
    permission_classes = [IsFacultyOrStudent]

    def get(self, request):
        queryset = AttendanceRecord.objects.select_related(
            'placement__organization', 'placement__student__user',
        ).prefetch_related('events')
        if request.user.role == 'STUDENT':
            queryset = queryset.filter(placement__student__user=request.user)
        else:
            for parameter, field in {
                'studentId': 'placement__student_id',
                'placementId': 'placement_id',
                'organizationId': 'placement__organization_id',
                'attendanceDate': 'attendance_date',
                'status': 'status',
            }.items():
                value = request.query_params.get(parameter)
                if value:
                    queryset = queryset.filter(**{field: value})
            search = request.query_params.get('search')
            if search:
                queryset = queryset.filter(
                    Q(placement__title__icontains=search)
                    | Q(placement__organization__name__icontains=search)
                    | Q(placement__student__registration_number__icontains=search)
                )
        return Response(AttendanceSerializer(queryset, many=True).data)


class AttendanceDetailView(APIView):
    authentication_classes = [SyncAuthentication, SessionAuthentication]
    permission_classes = [IsFacultyOrStudent]

    def get(self, request, pk):
        queryset = AttendanceRecord.objects.select_related(
            'placement__organization', 'placement__student__user',
        ).prefetch_related('events')
        if request.user.role == 'STUDENT':
            queryset = queryset.filter(placement__student__user=request.user)
        try:
            record = queryset.get(pk=pk)
        except AttendanceRecord.DoesNotExist:
            return Response({'detail': 'Attendance record not found.'}, status=404)
        return Response(AttendanceSerializer(record).data)


class AttendanceEventCreateView(APIView):
    authentication_classes = [SyncAuthentication]
    permission_classes = [IsStudent]

    def post(self, request):
        serializer = AttendanceEventCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        placement_id = data['placementId']
        try:
            placement = Placement.objects.get(id=placement_id, student__user=request.user)
        except Placement.DoesNotExist:
            return Response({'detail': 'Placement not found.'}, status=404)
        payload = {
            'eventType': data['eventType'],
            'attendanceDate': data['attendanceDate'],
            'occurredAt': data.get('occurredAt') or timezone.now(),
            'accuracyMeters': data.get('accuracyMeters'),
            'clientMutationId': data['clientMutationId'],
        }
        if data.get('latitude') is not None:
            payload['location'] = Point(data['longitude'], data['latitude'], srid=4326)
        try:
            event, created = record_attendance_event(request.user, placement, payload)
        except (ValueError, ValidationError) as exc:
            return Response({'detail': str(exc)}, status=400)
        return Response(AttendanceEventSerializer(event).data, status=201 if created else 200)


class FacultyAttendanceDetailView(AttendanceDetailView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsFaculty]


class LogbookListCreateView(APIView):
    authentication_classes = [SyncAuthentication, SessionAuthentication]
    permission_classes = [IsFacultyOrStudent]

    def get(self, request):
        entries = LogbookEntry.objects.select_related(
            'placement__organization', 'placement__student__user', 'reviewed_by',
        ).annotate(entryNumber=Window(
            expression=RowNumber(),
            partition_by=[F('placement__student_id')],
            order_by=[F('period_start').asc(), F('created_at').asc()],
        ))
        if request.user.role == 'STUDENT':
            entries = entries.filter(placement__student__user=request.user)
        else:
            for parameter, field in {
                'studentId': 'placement__student_id',
                'placementId': 'placement_id',
                'organizationId': 'placement__organization_id',
                'status': 'status',
                'periodStart': 'period_start',
                'periodEnd': 'period_end',
            }.items():
                value = request.query_params.get(parameter)
                if value:
                    entries = entries.filter(**{field: value})
            search = request.query_params.get('search')
            if search:
                entries = entries.filter(
                    Q(title__icontains=search)
                    | Q(description__icontains=search)
                    | Q(tasks_performed__icontains=search)
                    | Q(placement__student__registration_number__icontains=search)
                    | Q(placement__organization__name__icontains=search)
                )
        return Response(LogbookSerializer(entries, many=True).data)

    def post(self, request):
        if request.user.role != 'STUDENT':
            return Response({'detail': 'Only students can create logbooks.'}, status=403)
        placement = current_placement(request.user)
        if not placement:
            return Response({'detail': 'No current placement.'}, status=409)
        serializer = LogbookSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                entry = serializer.save(placement=placement)
        except IntegrityError:
            return Response(
                {'detail': 'A logbook entry already exists for this period. Edit the existing draft instead.'},
                status=status.HTTP_409_CONFLICT,
            )
        except ValidationError as exc:
            return Response({'detail': exc.message_dict}, status=400)
        return Response(LogbookSerializer(entry).data, status=201)


class LogbookDetailView(APIView):
    authentication_classes = [SyncAuthentication, SessionAuthentication]
    permission_classes = [IsFacultyOrStudent]

    def get_object(self, request, pk):
        queryset = LogbookEntry.objects.select_related(
            'placement__organization', 'placement__student__user', 'reviewed_by',
        )
        if request.user.role == 'STUDENT':
            queryset = queryset.filter(placement__student__user=request.user)
        return queryset.get(pk=pk)

    def get(self, request, pk):
        try:
            return Response(LogbookSerializer(self.get_object(request, pk)).data)
        except LogbookEntry.DoesNotExist:
            return Response({'detail': 'Logbook entry not found.'}, status=404)

    def patch(self, request, pk):
        if request.user.role != 'STUDENT':
            return Response({'detail': 'Only students can edit logbook content.'}, status=403)
        try:
            entry = self.get_object(request, pk)
        except LogbookEntry.DoesNotExist:
            return Response({'detail': 'Logbook entry not found.'}, status=404)
        if entry.status not in {LogbookStatus.DRAFT, LogbookStatus.REVISION_REQUIRED}:
            return Response({'detail': 'Only draft or revision-required logbooks can be edited.'}, status=409)
        protected = {
            'placementId', 'placement', 'studentId', 'status', 'submittedAt',
            'reviewedBy', 'reviewerComments', 'revisionNotes', 'reviewedAt',
        }
        forbidden = protected.intersection(request.data)
        if forbidden:
            return Response(
                {'detail': 'Owner, placement, status, and review fields are read-only for students.', 'fields': sorted(forbidden)},
                status=400,
            )
        serializer = LogbookSerializer(entry, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            serializer.save()
        except ValidationError as exc:
            return Response({'detail': exc.message_dict if hasattr(exc, 'message_dict') else str(exc)}, status=400)
        return Response(LogbookSerializer(entry).data)


class LogbookSubmitView(APIView):
    authentication_classes = [SyncAuthentication]
    permission_classes = [IsStudent]

    def post(self, request, pk):
        try:
            entry = LogbookEntry.objects.get(pk=pk, placement__student__user=request.user)
        except LogbookEntry.DoesNotExist:
            return Response({'detail': 'Logbook entry not found.'}, status=404)
        if entry.status not in {LogbookStatus.DRAFT, LogbookStatus.REVISION_REQUIRED}:
            return Response({'detail': 'Only draft or revision-required logbooks can be submitted.'}, status=409)
        if not entry.tasks_performed.strip():
            return Response({'tasksPerformed': ['Tasks performed are required before submission.']}, status=400)
        entry.status = LogbookStatus.RESUBMITTED if entry.status == LogbookStatus.REVISION_REQUIRED else LogbookStatus.SUBMITTED
        entry.submitted_at = timezone.now()
        entry.reviewer_comments = ''
        entry.revision_notes = ''
        entry.save(update_fields=['status', 'submitted_at', 'reviewer_comments', 'revision_notes', 'updated_at'])
        return Response(LogbookSerializer(entry).data)


class FacultyLogbookDetailView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsFaculty]

    def post(self, request, pk):
        try:
            entry = LogbookEntry.objects.get(pk=pk)
        except LogbookEntry.DoesNotExist:
            return Response({'detail': 'Logbook entry not found.'}, status=404)
        decision = request.data.get('decision')
        if decision not in {
            LogbookStatus.UNDER_REVIEW, LogbookStatus.APPROVED,
            LogbookStatus.REVISION_REQUIRED,
        }:
            return Response({'decision': ['Use UNDER_REVIEW, APPROVED, or REVISION_REQUIRED.']}, status=400)
        if entry.status not in {LogbookStatus.SUBMITTED, LogbookStatus.RESUBMITTED, LogbookStatus.UNDER_REVIEW}:
            return Response({'detail': 'Only submitted logbooks can be reviewed.'}, status=409)
        if decision == LogbookStatus.REVISION_REQUIRED and not request.data.get('revisionNotes', '').strip():
            return Response({'revisionNotes': ['Revision notes are required.']}, status=400)
        entry.status = decision
        entry.reviewed_by = request.user
        entry.reviewed_at = timezone.now()
        entry.reviewer_comments = request.data.get('reviewerComments', '').strip()
        entry.revision_notes = request.data.get('revisionNotes', '').strip()
        entry.save(update_fields=[
            'status', 'reviewed_by', 'reviewed_at', 'reviewer_comments',
            'revision_notes', 'updated_at',
        ])
        return Response(LogbookSerializer(entry).data)


MAX_DOCUMENT_SIZE = 10 * 1024 * 1024
ALLOWED_DOCUMENT_TYPES = {
    'application/pdf': ('.pdf', b'%PDF'),
    'image/jpeg': ('.jpg', b'\xff\xd8\xff'),
    'image/png': ('.png', b'\x89PNG\r\n\x1a\n'),
}


def safe_document_filename(name):
    basename = os.path.basename(name or 'document')
    cleaned = re.sub(r'[^A-Za-z0-9._-]', '_', basename).strip('._')
    return (cleaned or 'document')[:255]


def validate_document_file(uploaded_file):
    if not uploaded_file or not uploaded_file.name:
        raise ValueError('A document file is required.')
    if uploaded_file.size <= 0:
        raise ValueError('The document file cannot be empty.')
    if uploaded_file.size > MAX_DOCUMENT_SIZE:
        raise ValueError('The document exceeds the 10 MB size limit.')
    content_type = (uploaded_file.content_type or '').lower()
    if content_type not in ALLOWED_DOCUMENT_TYPES:
        raise ValueError('Unsupported document type. Use PDF, JPEG, or PNG.')
    extension, signature = ALLOWED_DOCUMENT_TYPES[content_type]
    uploaded_file.seek(0)
    header = uploaded_file.read(len(signature))
    uploaded_file.seek(0)
    if header != signature:
        raise ValueError('The file content does not match its declared type.')
    return safe_document_filename(uploaded_file.name), content_type, extension


class DocumentListView(APIView):
    authentication_classes = [SyncAuthentication, SessionAuthentication]
    permission_classes = [IsFacultyOrStudent]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        documents = PlacementDocument.objects.select_related(
            'placement__organization', 'placement__student__user', 'reviewer',
        )
        if request.user.role == 'STUDENT':
            documents = documents.filter(placement__student__user=request.user)
        else:
            for parameter, field in {
                'studentId': 'placement__student_id',
                'placementId': 'placement_id',
                'organizationId': 'placement__organization_id',
                'documentType': 'document_type',
                'status': 'status',
            }.items():
                value = request.query_params.get(parameter)
                if value:
                    documents = documents.filter(**{field: value})
        return Response(DocumentSerializer(documents, many=True).data)

    def post(self, request):
        if request.user.role != 'STUDENT':
            return Response({'detail': 'Only students can upload placement documents.'}, status=403)
        placement = current_placement(request.user)
        if not placement or not request.FILES.get('file'):
            return Response({'detail': 'Placement and file are required.'}, status=400)
        file = request.FILES['file']
        try:
            filename, content_type, _ = validate_document_file(file)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=415)
        document_type = request.data.get('documentType', PlacementDocumentType.OTHER)
        if document_type not in PlacementDocumentType.values:
            return Response({'documentType': ['Unsupported document category.']}, status=400)
        document = PlacementDocument.objects.create(
            placement=placement,
            document_type=document_type,
            title=request.data.get('title', filename),
            original_filename=filename,
            mime_type=content_type,
            file_size=file.size,
            file=file,
            uploaded_by=request.user,
        )
        return Response(DocumentSerializer(document).data, status=201)


class DocumentDetailView(APIView):
    authentication_classes = [SyncAuthentication, SessionAuthentication]
    permission_classes = [IsFacultyOrStudent]

    def get_queryset(self, request):
        queryset = PlacementDocument.objects.select_related(
            'placement__organization', 'placement__student__user', 'reviewer',
        )
        if request.user.role == 'STUDENT':
            queryset = queryset.filter(placement__student__user=request.user)
        return queryset

    def get(self, request, pk):
        try:
            document = self.get_queryset(request).get(pk=pk)
        except PlacementDocument.DoesNotExist:
            return Response({'detail': 'Document not found.'}, status=404)
        return Response(DocumentSerializer(document).data)

    def delete(self, request, pk):
        if request.user.role != 'STUDENT':
            return Response({'detail': 'Only students can delete their uploaded documents.'}, status=403)
        try:
            document = self.get_queryset(request).get(pk=pk)
        except PlacementDocument.DoesNotExist:
            return Response({'detail': 'Document not found.'}, status=404)
        if document.status not in {PlacementDocumentStatus.UPLOADED, PlacementDocumentStatus.REVISION_REQUIRED}:
            return Response({'detail': 'Reviewed documents cannot be deleted.'}, status=409)
        document.file.delete(save=False)
        document.delete()
        return Response(status=204)


class DocumentDownloadView(APIView):
    authentication_classes = [SyncAuthentication, SessionAuthentication]
    permission_classes = [IsFacultyOrStudent]

    def get(self, request, pk):
        queryset = PlacementDocument.objects.select_related('placement__student__user')
        if request.user.role == 'STUDENT':
            queryset = queryset.filter(placement__student__user=request.user)
        try:
            document = queryset.get(pk=pk)
        except PlacementDocument.DoesNotExist:
            return Response({'detail': 'Document not found.'}, status=404)
        if not document.file:
            return Response({'detail': 'Document file is unavailable.'}, status=404)
        response = FileResponse(document.file.open('rb'), content_type=document.mime_type or 'application/octet-stream')
        response['Content-Disposition'] = f'attachment; filename="{safe_document_filename(document.original_filename)}"'
        return response


class DocumentReplaceView(APIView):
    authentication_classes = [SyncAuthentication]
    permission_classes = [IsStudent]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        try:
            document = PlacementDocument.objects.get(pk=pk, placement__student__user=request.user)
        except PlacementDocument.DoesNotExist:
            return Response({'detail': 'Document not found.'}, status=404)
        if document.status not in {PlacementDocumentStatus.UPLOADED, PlacementDocumentStatus.REVISION_REQUIRED}:
            return Response({'detail': 'Reviewed documents cannot be replaced.'}, status=409)
        file = request.FILES.get('file')
        try:
            filename, content_type, _ = validate_document_file(file)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=415)
        old_file = document.file.name
        document.file = file
        document.original_filename = filename
        document.mime_type = content_type
        document.file_size = file.size
        document.status = PlacementDocumentStatus.UPLOADED
        document.reviewer = None
        document.review_notes = ''
        document.reviewed_at = None
        document.save(update_fields=[
            'file', 'original_filename', 'mime_type', 'file_size', 'status',
            'reviewer', 'review_notes', 'reviewed_at', 'updated_at',
        ])
        if old_file and old_file != document.file.name:
            document.file.storage.delete(old_file)
        return Response(DocumentSerializer(document).data)


class FacultyDocumentReviewView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsFaculty]

    def post(self, request, pk):
        try:
            document = PlacementDocument.objects.get(pk=pk)
        except PlacementDocument.DoesNotExist:
            return Response({'detail': 'Document not found.'}, status=404)
        decision = request.data.get('decision')
        if decision not in {
            PlacementDocumentStatus.UNDER_REVIEW,
            PlacementDocumentStatus.APPROVED,
            PlacementDocumentStatus.REVISION_REQUIRED,
            PlacementDocumentStatus.REJECTED,
        }:
            return Response({'decision': ['Use UNDER_REVIEW, APPROVED, REVISION_REQUIRED, or REJECTED.']}, status=400)
        if decision in {PlacementDocumentStatus.REVISION_REQUIRED, PlacementDocumentStatus.REJECTED} and not request.data.get('reviewNotes', '').strip():
            return Response({'reviewNotes': ['Review notes are required.']}, status=400)
        document.status = decision
        document.reviewer = request.user
        document.review_notes = request.data.get('reviewNotes', '').strip()
        document.reviewed_at = timezone.now()
        document.save(update_fields=['status', 'reviewer', 'review_notes', 'reviewed_at', 'updated_at'])
        return Response(DocumentSerializer(document).data)


class ReportListView(APIView):
    authentication_classes = [SyncAuthentication]
    permission_classes = [IsStudent]

    def get(self, request):
        reports = FinalReport.objects.filter(placement__student__user=request.user)
        return Response(ReportSerializer(reports, many=True).data)

    def post(self, request):
        placement = current_placement(request.user)
        if not placement:
            return Response({'detail': 'No current placement.'}, status=409)
        title = str(request.data.get('title') or '').strip()
        if not title:
            return Response({'title': ['A report title is required.']}, status=400)
        latest = FinalReport.objects.filter(placement=placement).order_by('-version').first()
        report = FinalReport.objects.create(
            placement=placement,
            version=(latest.version + 1) if latest else 1,
            title=title,
            summary=str(request.data.get('summary') or '').strip(),
            document_reference=str(request.data.get('documentReference') or '').strip(),
        )
        return Response(ReportSerializer(report).data, status=201)


class FacultyReportView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsFaculty]

    def get(self, request):
        reports = FinalReport.objects.filter(placement__student__isnull=False).select_related('placement__student__user')
        student_id = request.query_params.get('studentId')
        if student_id:
            reports = reports.filter(placement__student_id=student_id)
        return Response(ReportSerializer(reports, many=True).data)


class ReportDetailView(APIView):
    authentication_classes = [SyncAuthentication]
    permission_classes = [IsStudent]

    def get_object(self, request, pk):
        return FinalReport.objects.get(pk=pk, placement__student__user=request.user)

    def patch(self, request, pk):
        try:
            report = self.get_object(request, pk)
        except FinalReport.DoesNotExist:
            return Response({'detail': 'Final report not found.'}, status=404)
        if report.status not in {'DRAFT', 'REVISION_REQUIRED'}:
            return Response({'detail': 'Only draft or revision-required reports can be edited.'}, status=409)
        for incoming, field in {'title': 'title', 'summary': 'summary', 'documentReference': 'document_reference'}.items():
            if incoming in request.data:
                setattr(report, field, str(request.data[incoming]).strip())
        report.save()
        return Response(ReportSerializer(report).data)


class ReportSubmitView(APIView):
    authentication_classes = [SyncAuthentication]
    permission_classes = [IsStudent]

    def post(self, request, pk):
        try:
            report = FinalReport.objects.get(pk=pk, placement__student__user=request.user)
        except FinalReport.DoesNotExist:
            return Response({'detail': 'Final report not found.'}, status=404)
        if report.status not in {'DRAFT', 'REVISION_REQUIRED'}:
            return Response({'detail': 'Only draft or revision-required reports can be submitted.'}, status=409)
        if not report.title or not report.summary:
            return Response({'detail': 'A title and summary are required before submission.'}, status=400)
        report.status = 'SUBMITTED'
        report.submitted_by = request.user
        report.submitted_at = timezone.now()
        report.reviewer_comments = ''
        report.revision_notes = ''
        report.save(update_fields=['status', 'submitted_by', 'submitted_at', 'reviewer_comments', 'revision_notes', 'updated_at'])
        return Response(ReportSerializer(report).data)


class NotificationListView(APIView):
    authentication_classes = [SyncAuthentication]
    permission_classes = [IsStudent]

    def get(self, request):
        return Response(NotificationSerializer(
            request.user.notifications.all()[:100], many=True
        ).data)

    def post(self, request):
        notification = request.user.notifications.get(pk=request.data.get('id'))
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=['is_read', 'read_at'])
        return Response(NotificationSerializer(notification).data)


class FacultyNotificationView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsFaculty]

    def get(self, request):
        notifications = Notification.objects.select_related('recipient', 'recipient__student_profile').filter(
            recipient__role=UserRole.STUDENT,
        )[:200]
        return Response(NotificationSerializer(notifications, many=True).data)


class CompletionView(APIView):
    authentication_classes = [SyncAuthentication]
    permission_classes = [IsStudent]

    def get(self, request):
        placement = current_placement(request.user)
        completion = Completion.objects.filter(placement=placement).first() if placement else None
        # Return an explicit JSON null when a student has no placement or
        # completion record. DRF's Response(None) produces an empty response
        # without a JSON content type, which breaks the mobile bootstrap JSON
        # contract for newly registered students.
        if completion is None:
            return JsonResponse(None, safe=False)
        return Response(CompletionSerializer(completion).data)


class FacultyOverviewView(APIView):
    permission_classes = [IsFaculty]

    def get(self, request):
        return Response({
            'registeredStudents': StudentProfile.objects.count(),
            'activePlacements': Placement.objects.filter(status='ACTIVE').count(),
            'organizations': Organization.objects.filter(is_active=True).count(),
            'logbooksSubmitted': LogbookEntry.objects.filter(status__in=['SUBMITTED', 'UNDER_REVIEW', 'APPROVED']).count(),
            'studentsRequiringAttention': StudentProfile.objects.filter(
                placements__attendance_records__status='ABSENT'
            ).distinct().count(),
        })


class FacultyStudentsView(APIView):
    permission_classes = [IsFaculty]

    def get(self, request):
        queryset = StudentProfile.objects.select_related('user').prefetch_related('placements__organization')
        term = request.query_params.get('search')
        if term:
            queryset = queryset.filter(Q(registration_number__icontains=term) | Q(user__first_name__icontains=term) | Q(user__last_name__icontains=term))
        return Response(StudentSerializer(queryset[:200], many=True).data)


class FacultyStudent360View(APIView):
    permission_classes = [IsFaculty]

    def get(self, request, pk):
        try:
            student = StudentProfile.objects.select_related('user').get(pk=pk)
        except StudentProfile.DoesNotExist:
            return Response({'detail': 'Student not found.'}, status=404)
        placements = Placement.objects.filter(student=student).select_related('organization')
        attendance = AttendanceRecord.objects.filter(placement__student=student).prefetch_related('events')
        logbooks = LogbookEntry.objects.filter(placement__student=student)
        return Response({
            'student': StudentSerializer(student).data,
            'placements': PlacementSerializer(placements, many=True).data,
            'attendance': AttendanceSerializer(attendance[:100], many=True).data,
            'logbooks': LogbookSerializer(logbooks[:100], many=True).data,
            'documents': DocumentSerializer(PlacementDocument.objects.filter(placement__student=student), many=True).data,
            'reports': ReportSerializer(FinalReport.objects.filter(placement__student=student), many=True).data,
            'completion': CompletionSerializer(Completion.objects.filter(placement__student=student).first()).data if Completion.objects.filter(placement__student=student).exists() else None,
        })


class FacultyOrganizationsView(APIView):
    permission_classes = [IsFaculty]

    def get(self, request):
        organizations = Organization.objects.annotate(studentCount=Count('placements__student', distinct=True))
        return Response([dict(OrganizationSerializer(o).data, studentCount=o.studentCount) for o in organizations[:200]])


class FacultyGISView(APIView):
    permission_classes = [IsFaculty]

    def get(self, request):
        placements = Placement.objects.filter(placement_location__isnull=False).select_related('organization', 'student__user')
        return Response([{
            'placementId': str(p.id), 'studentId': str(p.student_id),
            'studentName': p.student.user.get_full_name(),
            'organizationName': p.organization.name,
            'latitude': p.placement_location.y, 'longitude': p.placement_location.x,
        } for p in placements[:1000]])


@method_decorator(csrf_protect, name='dispatch')
class FacultySessionView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        authenticated = is_faculty_user(request.user)
        return Response({
            'csrfToken': get_token(request),
            'authenticated': authenticated,
            'user': {
                'id': str(request.user.id), 'email': request.user.email,
                'fullName': request.user.get_full_name(), 'phone': request.user.phone_number,
                'role': request.user.role,
            } if authenticated else None,
        })

    def post(self, request):
        email = str(request.data.get('email') or '').strip().lower()
        password = request.data.get('password')
        user = authenticate(request, username=email, password=password)
        if not user:
            return Response({'detail': 'Invalid faculty credentials.'}, status=401)
        if not is_faculty_user(user):
            return Response({'detail': 'Invalid faculty credentials.'}, status=401)
        login(request, user)
        return Response({'authenticated': True, 'user': {
            'id': str(user.id), 'email': user.email, 'fullName': user.get_full_name(),
            'phone': user.phone_number, 'role': user.role,
        }})

    def delete(self, request):
        logout(request)
        return Response(status=204)


@method_decorator(csrf_protect, name='dispatch')
class FacultyAccountCreateView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = FacultyAccountCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        if User.objects.filter(email=values['email']).exists():
            return Response({'email': ['An account with this email already exists.']}, status=409)
        name_parts = values['fullName'].split(maxsplit=1)
        user = User.objects.create_user(
            values['email'], password=values['password'],
            first_name=name_parts[0], last_name=name_parts[1] if len(name_parts) > 1 else '',
            phone_number=values['phone'], role=UserRole.ACADEMIC_SUPERVISOR,
        )
        return Response({
            'id': str(user.id), 'fullName': user.get_full_name(), 'email': user.email,
            'phone': user.phone_number, 'role': user.role,
        }, status=201)
