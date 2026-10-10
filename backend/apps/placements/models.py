import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.contrib.gis.db import models

class PlacementStatus(models.TextChoices):
    PENDING_SETUP = 'PENDING_SETUP', 'Pending setup'
    APPROVED = 'APPROVED', 'Approved'
    ACTIVE = 'ACTIVE', 'Active'
    SUSPENDED = 'SUSPENDED', 'Suspended'
    COMPLETED = 'COMPLETED', 'Completed'
    CANCELLED = 'CANCELLED', 'Cancelled'

    # Retained for compatibility with rows created before the application
    # workflow was introduced. New placements must use the lifecycle above.
    NOT_ASSIGNED = 'NOT_ASSIGNED', 'Not assigned'
    REQUESTED = 'REQUESTED', 'Requested'
    SUBMITTED = 'SUBMITTED', 'Submitted'


class ApprovalStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    APPROVED = 'APPROVED', 'Approved'
    REJECTED = 'REJECTED', 'Rejected'


class ApplicationStatus(models.TextChoices):
    DRAFT = 'DRAFT', 'Draft'
    SUBMITTED = 'SUBMITTED', 'Submitted'
    UNDER_REVIEW = 'UNDER_REVIEW', 'Under review'
    CHANGES_REQUESTED = 'CHANGES_REQUESTED', 'Changes requested'
    ORGANIZATION_ACCEPTED = 'ORGANIZATION_ACCEPTED', 'Organization accepted'
    ORGANIZATION_REJECTED = 'ORGANIZATION_REJECTED', 'Organization rejected'
    APPROVED = 'APPROVED', 'Approved'
    REJECTED = 'REJECTED', 'Rejected'
    WITHDRAWN = 'WITHDRAWN', 'Withdrawn'
    CONVERTED = 'CONVERTED', 'Converted'
    EXPIRED = 'EXPIRED', 'Expired'


class FinalReportStatus(models.TextChoices):
    DRAFT = 'DRAFT', 'Draft'
    SUBMITTED = 'SUBMITTED', 'Submitted'
    UNDER_REVIEW = 'UNDER_REVIEW', 'Under review'
    REVISION_REQUIRED = 'REVISION_REQUIRED', 'Revision required'
    APPROVED = 'APPROVED', 'Approved'
    REJECTED = 'REJECTED', 'Rejected'


class CompletionStatus(models.TextChoices):
    NOT_READY = 'NOT_READY', 'Not ready'
    READY_FOR_REVIEW = 'READY_FOR_REVIEW', 'Ready for review'
    UNDER_REVIEW = 'UNDER_REVIEW', 'Under review'
    REVISION_REQUIRED = 'REVISION_REQUIRED', 'Revision required'
    APPROVED = 'APPROVED', 'Approved'
    REJECTED = 'REJECTED', 'Rejected'


class Application(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(
        'students.StudentProfile', on_delete=models.PROTECT, related_name='applications'
    )
    organization = models.ForeignKey(
        'organizations.Organization', on_delete=models.PROTECT,
        null=True, blank=True, related_name='applications'
    )
    title = models.CharField(max_length=255)
    organization_department = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    objectives = models.TextField(blank=True)
    start_date = models.DateField()
    expected_end_date = models.DateField()
    status = models.CharField(
        max_length=24, choices=ApplicationStatus.choices, default=ApplicationStatus.DRAFT
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    academic_reviewer = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reviewed_applications'
    )
    academic_reviewed_at = models.DateTimeField(null=True, blank=True)
    organization_decided_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='organization_application_decisions'
    )
    organization_decided_at = models.DateTimeField(null=True, blank=True)
    final_approved_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='approved_applications'
    )
    final_approved_at = models.DateTimeField(null=True, blank=True)
    rejected_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rejected_applications'
    )
    rejected_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    revision_reason = models.TextField(blank=True)
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    converted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(expected_end_date__gte=models.F('start_date')),
                name='application_expected_end_after_start',
            ),
        ]
        indexes = [
            models.Index(fields=['student', 'status']),
            models.Index(fields=['organization', 'status']),
            models.Index(fields=['status', 'created_at']),
        ]

    def clean(self):
        errors = {}
        if self.expected_end_date and self.start_date and self.expected_end_date < self.start_date:
            errors['expected_end_date'] = 'Expected end date cannot precede start date.'
        if self.status in {
            ApplicationStatus.SUBMITTED, ApplicationStatus.UNDER_REVIEW,
            ApplicationStatus.CHANGES_REQUESTED, ApplicationStatus.ORGANIZATION_ACCEPTED,
            ApplicationStatus.ORGANIZATION_REJECTED, ApplicationStatus.APPROVED,
            ApplicationStatus.REJECTED, ApplicationStatus.CONVERTED,
        } and not self.submitted_at:
            errors['submitted_at'] = 'This application state requires a submission time.'
        if self.status == ApplicationStatus.CHANGES_REQUESTED and not self.revision_reason:
            errors['revision_reason'] = 'Changes requested requires a revision reason.'
        if self.status in {ApplicationStatus.ORGANIZATION_ACCEPTED, ApplicationStatus.ORGANIZATION_REJECTED} and not self.organization_id:
            errors['organization'] = 'An organization decision requires an organization.'
        if self.status in {ApplicationStatus.ORGANIZATION_REJECTED, ApplicationStatus.REJECTED} and not self.rejection_reason:
            errors['rejection_reason'] = 'Rejected applications require a reason.'
        if self.status in {ApplicationStatus.ORGANIZATION_REJECTED, ApplicationStatus.REJECTED}:
            if not self.rejected_by_id or not self.rejected_at:
                errors['rejected_at'] = 'Rejected applications require an actor and time.'
        if self.status == ApplicationStatus.WITHDRAWN and not self.withdrawn_at:
            errors['withdrawn_at'] = 'Withdrawn applications require a withdrawal time.'
        if self.status == ApplicationStatus.CONVERTED and not self.converted_at:
            errors['converted_at'] = 'Converted applications require a conversion time.'
        if self.status in {
            ApplicationStatus.ORGANIZATION_ACCEPTED,
            ApplicationStatus.ORGANIZATION_REJECTED,
        }:
            if not self.organization_decided_by_id or not self.organization_decided_at:
                errors['organization_decided_at'] = 'Organization decisions require an actor and time.'
        if self.status == ApplicationStatus.APPROVED:
            if self.organization_id and (
                not self.organization_decided_by_id or not self.organization_decided_at
            ):
                errors['organization_decided_at'] = 'Approval requires a complete organization decision.'
            if not self.final_approved_by_id or not self.final_approved_at:
                errors['final_approved_at'] = 'Approval requires an approving user and time.'
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.student.registration_number} - {self.title}'


class Placement(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    application = models.OneToOneField(
        Application, on_delete=models.PROTECT, null=True, blank=True,
        related_name='placement'
    )
    student = models.ForeignKey(
        'students.StudentProfile', on_delete=models.PROTECT, related_name='placements'
    )
    organization = models.ForeignKey(
        'organizations.Organization', on_delete=models.PROTECT, related_name='placements'
    )
    # Deprecated compatibility fields. SupervisorAssignment is canonical for
    # all new workflow operations and preserves assignment history.
    industry_supervisor = models.ForeignKey(
        'organizations.OrganizationSupervisor',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='placements',
    )
    academic_supervisor = models.ForeignKey(
        'accounts.User', on_delete=models.PROTECT, null=True, blank=True, related_name='academic_placements'
    )
    title = models.CharField(max_length=255)
    organization_department = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    objectives = models.TextField(blank=True)
    start_date = models.DateField()
    expected_end_date = models.DateField()
    actual_end_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=16, choices=PlacementStatus.choices, default=PlacementStatus.PENDING_SETUP
    )
    approval_status = models.CharField(
        max_length=16, choices=ApprovalStatus.choices, default=ApprovalStatus.PENDING
    )
    approved_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_placements'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    placement_location = models.PointField(srid=4326, null=True, blank=True, spatial_index=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    suspended_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-start_date', '-created_at']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(expected_end_date__gte=models.F('start_date')),
                name='placement_expected_end_after_start',
            ),
            models.CheckConstraint(
                condition=models.Q(actual_end_date__isnull=True)
                | models.Q(actual_end_date__gte=models.F('start_date')),
                name='placement_actual_end_after_start',
            ),
            models.CheckConstraint(
                condition=~models.Q(status='ACTIVE')
                | models.Q(approval_status='APPROVED'),
                name='placement_active_requires_approval',
            ),
            models.UniqueConstraint(
                fields=['student'],
                condition=models.Q(status='ACTIVE'),
                name='one_active_placement_per_student',
            ),
        ]
        indexes = [
            models.Index(fields=['student', 'status']),
            models.Index(fields=['organization', 'status']),
            models.Index(fields=['approval_status']),
            models.Index(fields=['start_date', 'expected_end_date']),
        ]

    def clean(self):
        errors = {}
        if self.expected_end_date and self.start_date and self.expected_end_date < self.start_date:
            errors['expected_end_date'] = 'Expected end date cannot precede start date.'
        if self.actual_end_date and self.start_date and self.actual_end_date < self.start_date:
            errors['actual_end_date'] = 'Actual end date cannot precede start date.'
        if self.status == PlacementStatus.ACTIVE and self.approval_status != ApprovalStatus.APPROVED:
            errors['status'] = 'An active placement must be approved.'
        if self.status == PlacementStatus.ACTIVE and not self.activated_at:
            errors['activated_at'] = 'Active placements require an activation time.'
        if self.application_id:
            if self.application.status not in {ApplicationStatus.APPROVED, ApplicationStatus.CONVERTED}:
                errors['application'] = 'A placement requires an approved or converted application.'
            if self.application.student_id != self.student_id:
                errors['student'] = 'Placement student must match the application student.'
            if self.application.organization_id and self.application.organization_id != self.organization_id:
                errors['organization'] = 'Placement organization must match the application organization.'
        if self.industry_supervisor_id:
            if self.organization_id and self.industry_supervisor.organization_id != self.organization_id:
                errors['industry_supervisor'] = 'Industry supervisor must belong to the organization.'
        if self.academic_supervisor_id and self.academic_supervisor.role != 'ACADEMIC_SUPERVISOR':
            errors['academic_supervisor'] = 'Academic supervisor must have the academic supervisor role.'
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.student.registration_number} - {self.organization.name}'


class FinalReport(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    placement = models.ForeignKey(
        Placement, on_delete=models.CASCADE, related_name='final_reports'
    )
    version = models.PositiveIntegerField(default=1)
    title = models.CharField(max_length=255)
    summary = models.TextField(blank=True)
    document_reference = models.CharField(max_length=512, blank=True)
    status = models.CharField(
        max_length=20, choices=FinalReportStatus.choices, default=FinalReportStatus.DRAFT
    )
    submitted_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='submitted_final_reports'
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewer = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reviewed_final_reports'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewer_comments = models.TextField(blank=True)
    revision_notes = models.TextField(blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['placement', '-version']
        constraints = [
            models.UniqueConstraint(
                fields=['placement', 'version'], name='unique_placement_final_report_version'
            ),
        ]
        indexes = [
            models.Index(fields=['placement', 'status']),
            models.Index(fields=['status']),
        ]

    def clean(self):
        if self.version < 1:
            raise ValidationError({'version': 'Report version must be positive.'})
        if self.status in {
            FinalReportStatus.SUBMITTED, FinalReportStatus.UNDER_REVIEW,
            FinalReportStatus.REVISION_REQUIRED, FinalReportStatus.APPROVED,
        } and not self.submitted_at:
            raise ValidationError({'submitted_at': 'This report state requires a submission time.'})
        if self.status == FinalReportStatus.APPROVED and not self.approved_at:
            raise ValidationError({'approved_at': 'Approved reports require an approval time.'})
        if self.pk and not self._state.adding:
            previous = type(self).objects.get(pk=self.pk)
            if previous.status == FinalReportStatus.APPROVED:
                protected = (
                    'placement_id', 'version', 'title', 'summary', 'document_reference',
                    'status', 'submitted_by_id', 'submitted_at', 'reviewer_id',
                    'reviewed_at', 'reviewer_comments', 'revision_notes', 'approved_at',
                )
                if any(getattr(previous, field) != getattr(self, field) for field in protected):
                    raise ValidationError('Approved final report versions are immutable.')

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.placement} - report v{self.version}'


class Completion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    placement = models.OneToOneField(
        Placement, on_delete=models.CASCADE, related_name='completion'
    )
    final_report = models.ForeignKey(
        FinalReport, on_delete=models.PROTECT, null=True, blank=True,
        related_name='completions'
    )
    status = models.CharField(
        max_length=20, choices=CompletionStatus.choices, default=CompletionStatus.NOT_READY
    )
    verified_hours = models.DecimalField(
        max_digits=7, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)]
    )
    attendance_summary = models.TextField(blank=True)
    logbook_summary = models.TextField(blank=True)
    supervision_summary = models.TextField(blank=True)
    assessment_summary = models.TextField(blank=True)
    completion_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reviewed_completions'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='approved_completions'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    revision_reason = models.TextField(blank=True)
    rejection_reason = models.TextField(blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['status']),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(verified_hours__isnull=True) | models.Q(verified_hours__gte=0),
                name='completion_verified_hours_non_negative',
            ),
        ]

    def clean(self):
        if self.final_report_id and self.final_report.placement_id != self.placement_id:
            raise ValidationError({'final_report': 'Final report must belong to the placement.'})
        if self.status == CompletionStatus.REVISION_REQUIRED and not self.revision_reason:
            raise ValidationError({'revision_reason': 'Revision-required completion needs a reason.'})
        if self.status == CompletionStatus.REJECTED and not self.rejection_reason:
            raise ValidationError({'rejection_reason': 'Rejected completion needs a reason.'})
        if self.status == CompletionStatus.APPROVED:
            errors = {}
            if not self.final_report_id or self.final_report.status != FinalReportStatus.APPROVED:
                errors['final_report'] = 'Approved completion requires an approved final report.'
            if not self.approved_by_id:
                errors['approved_by'] = 'Approved completion requires an approving user.'
            if not self.approved_at:
                errors['approved_at'] = 'Approved completion requires an approval time.'
            if not self.completed_at:
                errors['completed_at'] = 'Approved completion requires a completion time.'
            if errors:
                raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.placement} - {self.status}'


class PlacementDocumentType(models.TextChoices):
    PLACEMENT_LETTER = 'PLACEMENT_LETTER', 'Placement letter'
    IDENTIFICATION = 'IDENTIFICATION', 'Identification'
    INSURANCE = 'INSURANCE', 'Insurance'
    OTHER = 'OTHER', 'Other'


class PlacementDocumentStatus(models.TextChoices):
    UPLOADED = 'UPLOADED', 'Uploaded'
    UNDER_REVIEW = 'UNDER_REVIEW', 'Under review'
    APPROVED = 'APPROVED', 'Approved'
    REVISION_REQUIRED = 'REVISION_REQUIRED', 'Revision required'
    REJECTED = 'REJECTED', 'Rejected'


class PlacementDocument(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    placement = models.ForeignKey(
        Placement, on_delete=models.CASCADE, related_name='documents'
    )
    document_type = models.CharField(max_length=32, choices=PlacementDocumentType.choices)
    title = models.CharField(max_length=255)
    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=128, blank=True)
    file_size = models.PositiveBigIntegerField(null=True, blank=True)
    file = models.FileField(upload_to='placement-documents/%Y/%m/')
    status = models.CharField(
        max_length=24, choices=PlacementDocumentStatus.choices,
        default=PlacementDocumentStatus.UPLOADED,
    )
    uploaded_by = models.ForeignKey(
        'accounts.User', on_delete=models.PROTECT, related_name='uploaded_placement_documents'
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    reviewer = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reviewed_placement_documents',
    )
    review_notes = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-uploaded_at']
        indexes = [
            models.Index(fields=['placement', 'document_type']),
            models.Index(fields=['status']),
        ]
