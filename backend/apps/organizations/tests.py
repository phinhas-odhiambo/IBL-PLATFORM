from django.test import TestCase
from django.core.exceptions import ValidationError
from django.contrib.gis.geos import Point

from apps.accounts.models import User, UserRole
from .models import Organization, OrganizationContact, OrganizationSupervisor, OrganizationType


class OrganizationTests(TestCase):
    def test_organization_and_gis_location(self):
        organization = Organization.objects.create(
            name='Spatial Works', organization_type=OrganizationType.PRIVATE_COMPANY,
            location=Point(36.8219, -1.2921, srid=4326), county='Nairobi',
        )
        self.assertEqual(organization.location.srid, 4326)

    def test_contact_belongs_to_organization(self):
        organization = Organization.objects.create(name='Host', organization_type=OrganizationType.NGO)
        contact = OrganizationContact.objects.create(organization=organization, name='Contact')
        self.assertEqual(organization.contacts.get(), contact)

    def test_supervisor_requires_industry_role(self):
        organization = Organization.objects.create(name='Host', organization_type=OrganizationType.NGO)
        user = User.objects.create_user('academic@example.com', password='test-password', role=UserRole.ACADEMIC_SUPERVISOR)
        supervisor = OrganizationSupervisor(organization=organization, user=user)
        with self.assertRaises(ValidationError):
            supervisor.full_clean()
