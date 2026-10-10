import uuid

from django.core.validators import MinValueValidator
from django.db import models


class AcademicStatus(models.TextChoices):
    ACTIVE = 'ACTIVE', 'Active'
    INACTIVE = 'INACTIVE', 'Inactive'
    COMPLETED = 'COMPLETED', 'Completed'
    SUSPENDED = 'SUSPENDED', 'Suspended'


class StudentProfile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        'accounts.User', on_delete=models.PROTECT, related_name='student_profile'
    )
    registration_number = models.CharField(max_length=64, unique=True)
    phone_number = models.CharField(max_length=32, blank=True)
    department = models.CharField(max_length=255)
    programme = models.CharField(max_length=255)
    year_of_study = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    admission_year = models.PositiveSmallIntegerField(null=True, blank=True)
    academic_status = models.CharField(
        max_length=16, choices=AcademicStatus.choices, default=AcademicStatus.ACTIVE
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['registration_number']
        indexes = [
            models.Index(fields=['department']),
            models.Index(fields=['programme']),
            models.Index(fields=['academic_status']),
        ]

    def __str__(self):
        return f'{self.registration_number} - {self.user.get_full_name() or self.user.email}'
