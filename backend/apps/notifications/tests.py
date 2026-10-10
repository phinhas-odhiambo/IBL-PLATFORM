from django.test import TestCase
from django.contrib.contenttypes.models import ContentType

from apps.accounts.models import User
from .models import Notification, NotificationType


class NotificationTests(TestCase):
    def test_notification_creation_and_optional_related_object(self):
        user = User.objects.create_user('student@example.com', password='test-password')
        notification = Notification.objects.create(
            recipient=user, notification_type=NotificationType.GENERAL,
            title='Welcome', message='Welcome to IBL Platform',
            related_content_type=ContentType.objects.get_for_model(user), related_object_id=str(user.pk),
        )
        self.assertFalse(notification.is_read)
        self.assertEqual(notification.related_object, user)
        notification.is_read = True
        notification.save(update_fields=['is_read'])
        self.assertTrue(Notification.objects.get(pk=notification.pk).is_read)
