import hashlib
import secrets
import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone


class UserRole(models.TextChoices):
    STUDENT = 'STUDENT', 'Student'
    INDUSTRY_SUPERVISOR = 'INDUSTRY_SUPERVISOR', 'Industry Supervisor'
    ACADEMIC_SUPERVISOR = 'ACADEMIC_SUPERVISOR', 'Academic Supervisor'
    ADMIN = 'ADMIN', 'Administrator'


class AccountStatus(models.TextChoices):
    ACTIVE = 'ACTIVE', 'Active'
    SUSPENDED = 'SUSPENDED', 'Suspended'
    INACTIVE = 'INACTIVE', 'Inactive'


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('The email address is required.')

        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('role', UserRole.ADMIN)
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('A superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('A superuser must have is_superuser=True.')

        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    phone_number = models.CharField(max_length=32, blank=True)
    role = models.CharField(
        max_length=32,
        choices=UserRole.choices,
        default=UserRole.STUDENT,
    )
    account_status = models.CharField(
        max_length=16,
        choices=AccountStatus.choices,
        default=AccountStatus.ACTIVE,
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    class Meta:
        ordering = ['email']

    def __str__(self):
        return self.email

    def get_full_name(self):
        return f'{self.first_name} {self.last_name}'.strip()

    def get_short_name(self):
        return self.first_name or self.email


class SyncCredential(models.Model):
    """Revocable credential used only for institutional-data synchronization.

    It is deliberately separate from the local mobile authentication account.
    The raw token is issued once and never stored; only lookup and password
    hashes are retained by the server.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sync_credentials')
    installation_id = models.CharField(max_length=128)
    lookup_hash = models.CharField(max_length=64, unique=True)
    token_hash = models.CharField(max_length=128)
    issued_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'installation_id'],
                condition=models.Q(revoked_at__isnull=True),
                name='unique_active_sync_installation',
            ),
        ]
        indexes = [
            models.Index(fields=['user', 'revoked_at']),
            models.Index(fields=['installation_id', 'revoked_at']),
        ]

    @classmethod
    def issue(cls, user, installation_id, expires_at=None):
        raw_token = secrets.token_urlsafe(48)
        credential = cls.objects.create(
            user=user,
            installation_id=installation_id,
            lookup_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
            token_hash=make_password(raw_token),
            expires_at=expires_at,
        )
        return credential, raw_token

    def matches(self, raw_token):
        if self.revoked_at or (self.expires_at and self.expires_at <= timezone.now()):
            return False
        return check_password(raw_token, self.token_hash)
