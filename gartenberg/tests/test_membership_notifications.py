from importlib import import_module

from django.apps import apps
from django.contrib.auth.models import Group, Permission
from django.test import TestCase

migration = import_module('gartenberg.migrations.0006_notify_membership_changes')


def _permission(codename):
    return Permission.objects.get(content_type__app_label='juntagrico', codename=codename)


class MembershipNotificationPermissionTest(TestCase):
    """UC-001 Nachbedingung / UC-011 GR-008: Die Koordination wird über beantragte und gekündigte
    Mitgliedschaften informiert (Datenmigration 0006)."""

    def test_gruppe_mit_abo_benachrichtigung_erhaelt_mitgliedschafts_benachrichtigungen(self):
        benachrichtigungen = Group.objects.create(name='Benachrichtigungen')
        benachrichtigungen.permissions.add(_permission('notified_on_subscription_creation'))
        andere = Group.objects.create(name='Finanzen')

        migration.grant_membership_notifications(apps, None)

        codenames = set(benachrichtigungen.permissions.values_list('codename', flat=True))
        self.assertTrue(set(migration.MEMBERSHIP_PERMISSIONS) <= codenames)
        self.assertFalse(andere.permissions.exists())

    def test_fehlende_berechtigungen_werden_angelegt(self):
        # Beim Upgrade existieren die Berechtigungen aus juntagrico 2.1 noch nicht
        Permission.objects.filter(codename__in=migration.MEMBERSHIP_PERMISSIONS).delete()
        gruppe = Group.objects.create(name='Benachrichtigungen')
        gruppe.permissions.add(_permission('notified_on_subscription_creation'))

        migration.grant_membership_notifications(apps, None)

        self.assertEqual(gruppe.permissions.filter(codename__in=migration.MEMBERSHIP_PERMISSIONS).count(), 2)

    def test_mehrfach_ausfuehren_ist_unschaedlich(self):
        gruppe = Group.objects.create(name='Benachrichtigungen')
        gruppe.permissions.add(_permission('notified_on_subscription_creation'))

        migration.grant_membership_notifications(apps, None)
        migration.grant_membership_notifications(apps, None)

        self.assertEqual(gruppe.permissions.count(), 3)
