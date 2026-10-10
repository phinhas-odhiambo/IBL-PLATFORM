import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class EntryType(models.TextChoices):
    DAILY = 'DAILY', 'Daily'
    WEEKLY = 'WEEKLY', 'Weekly'


class LogbookStatus(models.TextChoices):
    DRAFT = 'DRAFT', 'Draft'
    SUBMITTED = 'SUBMITTED', 'Submitted'
    UNDER_REVIEW = 'UNDER_REVIEW', 'Under review'
    APPROVED = 'APPROVED', 'Approved'
    REVISION_REQUIRED = 'REVISION_REQUIRED', 'Revision required'
    RESUBMITTED = 'RESUBMITTED', 'Resubmitted'


class LogbookEntry(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    placement = models.ForeignKey(
        'placements.Placement', on_delete=models.CASCADE, related_name='logbook_entries'
    )
    entry_type = models.CharField(max_length=8, choices=EntryType.choices)
    period_start = models.DateField()
    period_end = models.DateField()
    title = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    tasks_performed = models.TextField()
    skills_acquired = models.TextField(blank=True)
    tools_software_used = models.TextField(blank=True)
    challenges = models.TextField(blank=True)
    solutions = models.TextField(blank=True)
    hours_worked = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)]
    )
    status = models.CharField(max_length=20, choices=LogbookStatus.choices, default=LogbookStatus.DRAFT)
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_logbook_entries'
    )
    reviewer_comments = models.TextField(blank=True)
    revision_notes = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-period_start']
        constraints = [
            models.UniqueConstraint(
                fields=['placement', 'entry_type', 'period_start'], name='unique_logbook_period'
            ),
            models.CheckConstraint(
                condition=models.Q(period_end__gte=models.F('period_start')),
                name='logbook_period_end_after_start',
            ),
            models.CheckConstraint(
                condition=models.Q(hours_worked__isnull=True) | models.Q(hours_worked__gte=0),
                name='logbook_hours_non_negative',
            ),
        ]
        indexes = [
            models.Index(fields=['placement', 'period_start']),
            models.Index(fields=['status']),
        ]

    def clean(self):
        if self.period_end < self.period_start:
            raise ValidationError({'period_end': 'Period end cannot precede period start.'})
        if self.entry_type == EntryType.DAILY and self.period_end != self.period_start:
            raise ValidationError({'period_end': 'Daily entries must cover one date.'})
        if self.hours_worked is not None and self.hours_worked < 0:
            raise ValidationError({'hours_worked': 'Hours worked cannot be negative.'})

    def save(self, *args, **kwargs):
        if self.pk and not self._state.adding:
            previous = type(self).objects.get(pk=self.pk)
            locked_statuses = {
                LogbookStatus.SUBMITTED,
                LogbookStatus.UNDER_REVIEW,
                LogbookStatus.APPROVED,
                LogbookStatus.RESUBMITTED,
            }
            protected_fields = (
                'placement_id', 'entry_type', 'period_start', 'period_end',
                'title', 'description',
                'tasks_performed', 'skills_acquired', 'tools_software_used',
                'challenges', 'solutions', 'hours_worked',
            )
            if previous.status in locked_statuses and any(
                getattr(previous, field) != getattr(self, field) for field in protected_fields
            ):
                raise ValidationError('Submitted logbook content requires the revision workflow.')
        return super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.placement.student.registration_number} - {self.period_start}'
