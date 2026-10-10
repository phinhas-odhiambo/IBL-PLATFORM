import uuid

from django.core.exceptions import ValidationError
from django.contrib.gis.db import models


class OrganizationType(models.TextChoices):
    PRIVATE_COMPANY = 'PRIVATE_COMPANY', 'Private company'
    GOVERNMENT_AGENCY = 'GOVERNMENT_AGENCY', 'Government agency'
    NGO = 'NGO', 'NGO'
    ACADEMIC_INSTITUTION = 'ACADEMIC_INSTITUTION', 'Academic institution'
    RESEARCH_INSTITUTION = 'RESEARCH_INSTITUTION', 'Research institution'
    OTHER = 'OTHER', 'Other'


class Organization(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    organization_type = models.CharField(max_length=32, choices=OrganizationType.choices)
    registration_number = models.CharField(max_length=128, null=True, blank=True)
    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=32, blank=True)
    website = models.URLField(blank=True)
    physical_address = models.TextField(blank=True)
    county = models.CharField(max_length=128, blank=True)
    town_city = models.CharField(max_length=128, blank=True)
    location = models.PointField(srid=4326, null=True, blank=True, spatial_index=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(
                fields=['registration_number'],
                condition=models.Q(registration_number__isnull=False)
                & ~models.Q(registration_number=''),
                name='organizations_registration_number_unique',
            ),
        ]
        indexes = [
            models.Index(fields=['name']),
            models.Index(fields=['organization_type']),
            models.Index(fields=['county']),
            models.Index(fields=['is_active']),
        ]

    def __str__(self):
        return self.name


class OrganizationContact(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name='contacts'
    )
    name = models.CharField(max_length=255)
    job_title = models.CharField(max_length=255, blank=True)
    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=32, blank=True)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['organization', 'is_primary']),
        ]

    def __str__(self):
        return f'{self.name} - {self.organization.name}'


class OrganizationSupervisor(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.PROTECT, related_name='supervisors'
    )
    user = models.ForeignKey(
        'accounts.User', on_delete=models.PROTECT, related_name='organization_supervisor_roles'
    )
    job_title = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['organization', 'user'], name='organization_supervisor_unique'
            ),
        ]
        indexes = [
            models.Index(fields=['organization', 'is_active']),
            models.Index(fields=['user', 'is_active']),
        ]

    def clean(self):
        if self.user_id and self.user.role != 'INDUSTRY_SUPERVISOR':
            raise ValidationError({'user': 'User must have the industry supervisor role.'})

    def __str__(self):
        return f'{self.user.get_full_name() or self.user.email} - {self.organization.name}'
