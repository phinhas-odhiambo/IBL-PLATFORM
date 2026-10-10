import uuid

from django.core.exceptions import ValidationError
from django.contrib.gis.db import models


class SupervisorType(models.TextChoices):
    ACADEMIC = 'ACADEMIC', 'Academic'
    INDUSTRY = 'INDUSTRY', 'Industry'


class VisitStatus(models.TextChoices):
    SCHEDULED = 'SCHEDULED', 'Scheduled'
    COMPLETED = 'COMPLETED', 'Completed'
    CANCELLED = 'CANCELLED', 'Cancelled'
    MISSED = 'MISSED', 'Missed'


class SupervisorAssignment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    placement = models.ForeignKey(
        'placements.Placement', on_delete=models.CASCADE, related_name='supervisor_assignments'
    )
    supervisor = models.ForeignKey(
        'accounts.User', on_delete=models.PROTECT, related_name='supervisor_assignments'
    )
    supervisor_type = models.CharField(max_length=8, choices=SupervisorType.choices)
    assigned_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['placement', 'supervisor', 'supervisor_type'], name='unique_supervisor_assignment'
            ),
            models.UniqueConstraint(
                fields=['placement', 'supervisor_type'],
                condition=models.Q(is_primary=True),
                name='one_primary_supervisor_per_type',
            ),
        ]
        indexes = [
            models.Index(fields=['placement', 'supervisor_type']),
            models.Index(fields=['supervisor']),
        ]

    def clean(self):
        if not self.supervisor_id:
            return
        if self.ended_at and self.ended_at < self.assigned_at:
            raise ValidationError({'ended_at': 'Assignment end cannot precede assignment start.'})
        expected = {
            SupervisorType.ACADEMIC: 'ACADEMIC_SUPERVISOR',
            SupervisorType.INDUSTRY: 'INDUSTRY_SUPERVISOR',
        }[self.supervisor_type]
        if self.supervisor.role != expected:
            raise ValidationError({'supervisor': 'Supervisor role does not match supervisor type.'})
        if self.supervisor_type == SupervisorType.INDUSTRY and self.placement_id:
            if not self.placement.organization_id:
                return
            if not self.placement.organization.supervisors.filter(user_id=self.supervisor_id).exists():
                raise ValidationError({'supervisor': 'Industry supervisor must belong to the placement organization.'})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.placement} - {self.supervisor_type}'


class SupervisionVisit(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    placement = models.ForeignKey(
        'placements.Placement', on_delete=models.CASCADE, related_name='supervision_visits'
    )
    assignment = models.ForeignKey(
        SupervisorAssignment, on_delete=models.PROTECT, related_name='visits'
    )
    scheduled_at = models.DateTimeField(null=True, blank=True)
    visited_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=VisitStatus.choices, default=VisitStatus.SCHEDULED)
    visit_location = models.PointField(srid=4326, null=True, blank=True, spatial_index=True)
    observations = models.TextField(blank=True)
    issues_identified = models.TextField(blank=True)
    recommendations = models.TextField(blank=True)
    follow_up_actions = models.TextField(blank=True)
    supervisor_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(status=VisitStatus.COMPLETED)
                | models.Q(visited_at__isnull=False),
                name='completed_visit_requires_visited_at',
            ),
        ]
        indexes = [
            models.Index(fields=['placement', 'status']),
            models.Index(fields=['assignment', 'visited_at']),
        ]

    def clean(self):
        if self.assignment_id and self.placement_id and self.assignment.placement_id != self.placement_id:
            raise ValidationError({'assignment': 'Assignment must belong to the visit placement.'})
        if self.scheduled_at and self.visited_at and self.visited_at < self.scheduled_at:
            raise ValidationError({'visited_at': 'Visit time cannot precede scheduled time.'})
        if self.status == VisitStatus.COMPLETED and not self.visited_at:
            raise ValidationError({'visited_at': 'Completed visits require a visit time.'})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.placement} - {self.status}'
