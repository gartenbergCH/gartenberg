"""Migration 0029: neue Bezeichnung der Berechtigung für die Meldung zu Rechnungen."""
from importlib import import_module

from django.apps import apps
from django.contrib.auth.models import Group, Permission
from django.db import connection
from django.test import TestCase

from gartenberg.jobs.recipients import members_with_permission
from gartenberg.tests.test_assignment_amount import make_member

migration = import_module('gartenberg.migrations.0029_bills_report_permission')
CODENAME = 'receive_unpaid_bills'


class RenamePermissionTest(TestCase):
    def setUp(self):
        self.step = migration.Migration.operations[-1]
        self.permission = Permission.objects.get(codename=CODENAME)

    def assertName(self, name):
        self.assertEqual(list(Permission.objects.filter(codename=CODENAME).values_list('pk', 'name')),
                         [(self.permission.pk, name)])

    def test_zuweisungen_bleiben(self):
        Permission.objects.filter(pk=self.permission.pk).update(name=migration.OLD_NAME)
        anna, beat = (make_member(name, f'{name.lower()}@e2e-test.local') for name in ('Anna', 'Beat'))
        anna.user.user_permissions.add(self.permission)
        group = Group.objects.create(name='Finanzen')
        group.permissions.add(self.permission)
        beat.user.groups.add(group)

        self.step.code(apps, connection.schema_editor())
        self.assertName('Meldung zu Rechnungen erhalten')
        self.assertCountEqual(members_with_permission(CODENAME), [anna, beat])

        self.step.reverse_code(apps, connection.schema_editor())
        self.assertName('Meldung unbezahlter Rechnungen erhalten')
        self.assertCountEqual(members_with_permission(CODENAME), [anna, beat])

    def test_nur_diese_berechtigung(self):
        others = Permission.objects.exclude(pk=self.permission.pk).order_by('pk').values_list('pk', 'name')
        before = list(others)
        self.step.code(apps, connection.schema_editor())
        self.assertEqual(list(others.all()), before)

    def test_leere_datenbank(self):
        self.permission.delete()
        self.step.code(apps, connection.schema_editor())
        self.assertFalse(Permission.objects.filter(codename=CODENAME).exists())
