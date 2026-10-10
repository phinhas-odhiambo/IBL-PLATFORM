import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.contrib.gis.db import models


class AttendanceStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    PRESENT = 'PRESENT', 'Present'
    LATE = 'LATE', 'Late'
    ABSENT = 'ABSENT', 'Absent'
    ON_LEAVE = 'ON_LEAVE', 'On leave'
    REJECTED = 'REJECTED', 'Rejected'


class VerificationStatus(models.TextChoices):
    UNVERIFIED = 'UNVERIFIED', 'Unverified'
    VERIFIED = 'VERIFIED', 'Verified'
    FLAGGED = 'FLAGGED', 'Flagged'


class AttendanceRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    placement = models.ForeignKey(
        'placements.Placement', on_delete=models.CASCADE, related_name='attendance_records'
    )
    attendance_date = models.DateField()
    check_in_at = models.DateTimeField(null=True, blank=True)
    check_out_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=AttendanceStatus.choices, default=AttendanceStatus.PENDING)
    notes = models.TextField(blank=True)
    check_in_location = models.PointField(srid=4326, null=True, blank=True, spatial_index=True)
    check_out_location = models.PointField(srid=4326, null=True, blank=True, spatial_index=True)
    check_in_accuracy_meters = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)]
    )
    check_out_accuracy_meters = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)]
    )
    verification_status = models.CharField(
        max_length=16, choices=VerificationStatus.choices, default=VerificationStatus.UNVERIFIED
    )
    verified_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_attendance_records'
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-attendance_date']
        constraints = [
            models.UniqueConstraint(
                fields=['placement', 'attendance_date'], name='unique_placement_attendance_date'
            ),
            models.CheckConstraint(
                condition=models.Q(check_out_at__isnull=True)
                | models.Q(check_in_at__isnull=False, check_out_at__gte=models.F('check_in_at')),
                name='attendance_checkout_after_checkin',
            ),
            models.CheckConstraint(
                condition=models.Q(check_in_accuracy_meters__isnull=True)
                | models.Q(check_in_accuracy_meters__gte=0),
                name='attendance_checkin_accuracy_non_negative',
            ),
            models.CheckConstraint(
                condition=models.Q(check_out_accuracy_meters__isnull=True)
                | models.Q(check_out_accuracy_meters__gte=0),
                name='attendance_checkout_accuracy_non_negative',
            ),
        ]
        indexes = [
            models.Index(fields=['placement', 'attendance_date']),
            models.Index(fields=['status']),
            models.Index(fields=['verification_status']),
        ]

    def clean(self):
        if self.check_in_at and self.check_out_at and self.check_out_at < self.check_in_at:
            raise ValidationError({'check_out_at': 'Check-out cannot precede check-in.'})
        if self.check_in_accuracy_meters is not None and self.check_in_accuracy_meters < 0:
            raise ValidationError({'check_in_accuracy_meters': 'Accuracy cannot be negative.'})
        if self.check_out_accuracy_meters is not None and self.check_out_accuracy_meters < 0:
            raise ValidationError({'check_out_accuracy_meters': 'Accuracy cannot be negative.'})

    def __str__(self):
        return f'{self.placement.student.registration_number} - {self.attendance_date}'


class AttendanceEventType(models.TextChoices):
    CHECK_IN = 'CHECK_IN', 'Check in'
    CHECK_OUT = 'CHECK_OUT', 'Check out'


class GPSAccuracyClass(models.TextChoices):
    GOOD = 'GOOD', 'Good'
    FAIR = 'FAIR', 'Fair'
    POOR = 'POOR', 'Poor'


class AttendanceEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    attendance_record = models.ForeignKey(
        AttendanceRecord, on_delete=models.CASCADE, related_name='events'
    )
    event_type = models.CharField(max_length=16, choices=AttendanceEventType.choices)
    occurred_at = models.DateTimeField()
    location = models.PointField(srid=4326, null=True, blank=True, spatial_index=True)
    accuracy_meters = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    accuracy_class = models.CharField(
        max_length=8, choices=GPSAccuracyClass.choices, null=True, blank=True
    )
    client_mutation_id = models.CharField(max_length=128, unique=True)
    captured_by = models.ForeignKey(
        'accounts.User', on_delete=models.PROTECT, related_name='attendance_events'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['occurred_at']
        indexes = [
            models.Index(fields=['attendance_record', 'occurred_at']),
            models.Index(fields=['event_type', 'occurred_at']),
        ]
