import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class AssessmentType(models.TextChoices):
    INDUSTRY_SUPERVISOR = 'INDUSTRY_SUPERVISOR', 'Industry supervisor'
    ACADEMIC_SUPERVISOR = 'ACADEMIC_SUPERVISOR', 'Academic supervisor'
    FINAL = 'FINAL', 'Final'


class AssessmentStatus(models.TextChoices):
    DRAFT = 'DRAFT', 'Draft'
    SUBMITTED = 'SUBMITTED', 'Submitted'
    RETURNED = 'RETURNED', 'Returned'
    COMPLETED = 'COMPLETED', 'Completed'
    PUBLISHED = 'PUBLISHED', 'Published'


class AssessmentDefinition(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    assessment_type = models.CharField(max_length=24, choices=AssessmentType.choices)
    version = models.PositiveIntegerField(default=1)
    description = models.TextField(blank=True)
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['name', 'version'], name='unique_assessment_definition_version'),
        ]
        indexes = [
            models.Index(fields=['assessment_type', 'is_published']),
        ]

    def clean(self):
        if self.pk and not self._state.adding:
            previous = type(self).objects.get(pk=self.pk)
            if previous.is_published:
                protected = ('name', 'assessment_type', 'version', 'description')
                if any(getattr(previous, field) != getattr(self, field) for field in protected):
                    raise ValidationError('Published assessment definitions are immutable.')

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.name} v{self.version}'


class AssessmentCriterion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assessment_definition = models.ForeignKey(
        AssessmentDefinition, on_delete=models.CASCADE, related_name='criteria'
    )
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    maximum_score = models.DecimalField(max_digits=7, decimal_places=2, validators=[MinValueValidator(0.01)])
    weight = models.DecimalField(
        max_digits=7, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)]
    )
    display_order = models.PositiveIntegerField()
    is_required = models.BooleanField(default=True)

    class Meta:
        ordering = ['display_order']
        constraints = [
            models.UniqueConstraint(
                fields=['assessment_definition', 'display_order'], name='unique_assessment_criterion_order'
            ),
            models.CheckConstraint(
                condition=models.Q(maximum_score__gt=0), name='assessment_criterion_positive_maximum'
            ),
            models.CheckConstraint(
                condition=models.Q(weight__isnull=True) | models.Q(weight__gte=0),
                name='assessment_criterion_non_negative_weight',
            ),
        ]

    def clean(self):
        if self.assessment_definition_id and self.assessment_definition.is_published:
            if self.pk and not self._state.adding:
                previous = type(self).objects.get(pk=self.pk)
                protected = ('name', 'description', 'maximum_score', 'weight', 'display_order', 'is_required')
                if any(getattr(previous, field) != getattr(self, field) for field in protected):
                    raise ValidationError('Criteria of published definitions are immutable.')

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.assessment_definition.name}: {self.name}'


class Assessment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    placement = models.ForeignKey(
        'placements.Placement', on_delete=models.CASCADE, related_name='assessments'
    )
    definition = models.ForeignKey(
        AssessmentDefinition, on_delete=models.PROTECT, related_name='assessments'
    )
    assessor = models.ForeignKey(
        'accounts.User', on_delete=models.PROTECT, related_name='assessments_given'
    )
    assessment_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=AssessmentStatus.choices, default=AssessmentStatus.DRAFT)
    overall_score = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    overall_grade = models.CharField(max_length=32, blank=True)
    feedback = models.TextField(blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['placement', 'definition', 'assessor'], name='unique_placement_assessment_assessor'
            ),
            models.CheckConstraint(
                condition=models.Q(overall_score__isnull=True) | models.Q(overall_score__gte=0),
                name='assessment_overall_score_non_negative',
            ),
        ]
        indexes = [
            models.Index(fields=['placement', 'status']),
            models.Index(fields=['assessor', 'status']),
        ]

    def clean(self):
        if self.pk and not self._state.adding:
            previous = type(self).objects.get(pk=self.pk)
            if previous.status == AssessmentStatus.PUBLISHED:
                protected = (
                    'placement_id', 'definition_id', 'assessor_id', 'assessment_date',
                    'status', 'overall_score', 'overall_grade', 'feedback', 'submitted_at',
                    'completed_at', 'published_at',
                )
                if any(getattr(previous, field) != getattr(self, field) for field in protected):
                    raise ValidationError('Published assessments are immutable.')
        if not self.assessor_id or not self.definition_id:
            return
        role = self.assessor.role
        required_role = {
            AssessmentType.INDUSTRY_SUPERVISOR: 'INDUSTRY_SUPERVISOR',
            AssessmentType.ACADEMIC_SUPERVISOR: 'ACADEMIC_SUPERVISOR',
        }.get(self.definition.assessment_type)
        if required_role and role != required_role:
            raise ValidationError({'assessor': 'Assessor role does not match assessment type.'})
        if self.status == AssessmentStatus.PUBLISHED and not self.published_at:
            raise ValidationError({'published_at': 'Published assessments require a publication time.'})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.placement} - {self.definition.name}'


class AssessmentScore(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assessment = models.ForeignKey(
        Assessment, on_delete=models.CASCADE, related_name='scores'
    )
    criterion = models.ForeignKey(
        AssessmentCriterion, on_delete=models.PROTECT, related_name='scores'
    )
    score = models.DecimalField(max_digits=7, decimal_places=2, validators=[MinValueValidator(0)])
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['assessment', 'criterion'], name='unique_assessment_criterion_score'),
            models.CheckConstraint(condition=models.Q(score__gte=0), name='assessment_score_non_negative'),
        ]

    def clean(self):
        if self.pk and not self._state.adding and self.assessment.status == AssessmentStatus.PUBLISHED:
            previous = type(self).objects.get(pk=self.pk)
            if previous.score != self.score or previous.comment != self.comment:
                raise ValidationError('Scores of published assessments are immutable.')
        if self.assessment_id and self.criterion_id:
            if self.assessment.definition_id != self.criterion.assessment_definition_id:
                raise ValidationError({'criterion': 'Criterion must belong to the assessment definition.'})
            if self.score > self.criterion.maximum_score:
                raise ValidationError({'score': 'Score cannot exceed the criterion maximum.'})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.assessment} - {self.criterion.name}'
