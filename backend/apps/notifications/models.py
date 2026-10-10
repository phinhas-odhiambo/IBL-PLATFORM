import uuid

from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models


class NotificationType(models.TextChoices):
    PLACEMENT_SUBMITTED = 'PLACEMENT_SUBMITTED', 'Placement submitted'
    PLACEMENT_APPROVED = 'PLACEMENT_APPROVED', 'Placement approved'
    PLACEMENT_REJECTED = 'PLACEMENT_REJECTED', 'Placement rejected'
    ATTENDANCE_ISSUE = 'ATTENDANCE_ISSUE', 'Attendance issue'
    LOGBOOK_SUBMITTED = 'LOGBOOK_SUBMITTED', 'Logbook submitted'
    LOGBOOK_REVIEWED = 'LOGBOOK_REVIEWED', 'Logbook reviewed'
    SUPERVISION_SCHEDULED = 'SUPERVISION_SCHEDULED', 'Supervision scheduled'
    SUPERVISION_COMPLETED = 'SUPERVISION_COMPLETED', 'Supervision completed'
    ASSESSMENT_SUBMITTED = 'ASSESSMENT_SUBMITTED', 'Assessment submitted'
    ASSESSMENT_COMPLETED = 'ASSESSMENT_COMPLETED', 'Assessment completed'
    FINAL_REPORT_UPDATE = 'FINAL_REPORT_UPDATE', 'Final report update'
    GENERAL = 'GENERAL', 'General'


class Notification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE, related_name='notifications'
    )
    notification_type = models.CharField(max_length=32, choices=NotificationType.choices)
    title = models.CharField(max_length=255)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    related_content_type = models.ForeignKey(
        ContentType, on_delete=models.SET_NULL, null=True, blank=True, related_name='ibl_notifications'
    )
    related_object_id = models.CharField(max_length=64, null=True, blank=True)
    related_object = GenericForeignKey('related_content_type', 'related_object_id')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', 'is_read', 'created_at']),
            models.Index(fields=['related_content_type', 'related_object_id']),
        ]

    def __str__(self):
        return f'{self.recipient.email} - {self.title}'
