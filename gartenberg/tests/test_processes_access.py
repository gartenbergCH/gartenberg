"""Zugriff auf die Seiten der Prozesse (openspec: processes, «Zugriff nur mit ausdrücklicher Zuweisung»)."""
import datetime

from django.contrib.auth.models import Group, Permission
from django.test import TestCase, override_settings
from django.urls import get_resolver, reverse
from juntagrico.entity.member import Member

from gartenberg.models import Process, ProcessStep
from gartenberg.processes import urls
from gartenberg.tests.processes_base import ProcessMixin, step
from gartenberg.tests.test_assignment_amount import STORAGES, make_member

MENU = 'menu-processes'


@override_settings(STORAGES=STORAGES)
class RouteAccessTest(ProcessMixin, TestCase):
    """Prüft jede Route aus `gartenberg/processes/urls.py`, auch später ergänzte."""
    def setUp(self):
        super().setUp()
        self.start(step('a'))
        self.routes = [
            reverse(route.name, kwargs={
                name: {'pk': self.process.pk, 'key': 'a'}[name] for name in route.pattern.converters})
            for route in urls.urlpatterns]

    def responses(self):
        for address in self.routes:
            for method in ('get', 'post'):
                with self.subTest(address=address, method=method):
                    yield address, getattr(self.client, method)(address)

    def assertDenied(self, *allowed):
        for address, response in self.responses():
            if address in allowed:
                continue
            self.assertEqual(response.status_code, 403)
            self.assertNotContains(response, 'Mia', status_code=403)
        self.assertNotContains(self.client.get('/'), MENU)
        self.assertStatus(Process.RUNNING)
        self.assertFalse(ProcessStep.objects.exists())

    def superuser(self):
        user = make_member('Sina', 'sina@e2e-test.local').user
        user.is_superuser = user.is_staff = True
        user.save()
        return user

    def test_alle_routen_erfasst(self):
        """Eine Route ausserhalb der Liste entginge den übrigen Tests."""
        patterns = [str(pattern.pattern) for pattern in get_resolver().url_patterns]
        self.assertFalse([pattern for pattern in patterns if 'manage/processes' in pattern])
        self.assertGreaterEqual(len(self.routes), 10)

    def test_mitglied_ohne_zuweisung(self):
        self.client.force_login(make_member('Otto', 'otto@e2e-test.local').user)
        self.assertDenied()

    def test_superuser_ohne_zuweisung(self):
        self.client.force_login(self.superuser())
        # Beilagen gehören zu den Vorlagen, die Superuser in der Datenverwaltung sehen
        attachment = reverse('process-attachment', args=[self.process.pk])
        self.assertDenied(attachment)
        self.assertEqual(self.client.get(attachment).status_code, 404)

    def test_superuser_mit_zuweisung(self):
        user = self.superuser()
        user.user_permissions.add(Permission.objects.get(codename='manage_processes'))
        self.client.force_login(user)
        self.assertContains(self.client.get(reverse('process-list')), 'Mia Test')
        self.assertContains(self.client.get('/'), MENU)

    def test_ueber_eine_gruppe(self):
        group = Group.objects.create(name='Prozesse')
        group.permissions.add(Permission.objects.get(codename='manage_processes'))
        user = make_member('Gina', 'gina@e2e-test.local').user
        user.groups.add(group)
        self.client.force_login(user)
        self.assertContains(self.client.get('/'), MENU)
        for _, response in self.responses():
            self.assertNotEqual(response.status_code, 403)

    def test_deaktiviertes_mitglied(self):
        user = self.manager('Dora')
        self.client.force_login(user)
        Member.objects.filter(user=user).update(deactivation_date=datetime.date(2026, 1, 1))
        self.assertRedirectsToLogin()  # damit gilt auch die Anmeldung nicht mehr

    def test_deaktiviertes_konto(self):
        user = self.manager('Kurt')
        self.client.force_login(user)
        user.is_active = False
        user.save()
        self.assertRedirectsToLogin()

    def test_ohne_anmeldung(self):
        self.assertRedirectsToLogin()

    def assertRedirectsToLogin(self):
        for address, response in self.responses():
            self.assertRedirects(response, f'{reverse("login")}?next={address}', fetch_redirect_response=False)
        self.assertStatus(Process.RUNNING)
