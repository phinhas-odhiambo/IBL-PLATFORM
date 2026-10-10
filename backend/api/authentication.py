import hashlib

from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from apps.accounts.models import SyncCredential


class SyncAuthentication(BaseAuthentication):
    """Authenticate institutional sync requests without replacing local mobile login."""

    keyword = b'sync'

    def authenticate_header(self, request):
        return 'Sync'

    def authenticate(self, request):
        raw = request.headers.get('X-IBL-Sync-Token')
        if not raw:
            parts = get_authorization_header(request).split()
            if len(parts) == 2 and parts[0].lower() == self.keyword:
                raw = parts[1].decode()
        if not raw:
            return None
        lookup = hashlib.sha256(raw.encode()).hexdigest()
        credential = SyncCredential.objects.select_related('user').filter(
            lookup_hash=lookup, revoked_at__isnull=True,
        ).first()
        if not credential or not credential.matches(raw):
            raise AuthenticationFailed('Invalid or revoked synchronization credential.')
        credential.last_used_at = timezone.now()
        credential.save(update_fields=['last_used_at', 'updated_at'])
        return credential.user, credential
