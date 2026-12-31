"""Einstellungen des Kontaktsyncs (openspec: brevo-contact-sync)."""
import os
import runpy
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from gartenberg.brevo.blocked import report_blocked_contacts
from gartenberg.brevo.sync import preview_contacts, sync_contacts
from gartenberg.models import BrevoAccount, BrevoProtectedAddress
from gartenberg.tests.brevo_fake import KEYS, BrevoTestBase
from gartenberg.tests.test_assignment_amount import make_member


class SettingsModuleTest(SimpleTestCase):
    def load(self, **env):
        with mock.patch.dict(os.environ, env):
            for name in {'JUNTAGRICO_DEBUG', 'JUNTAGRICO_STAGING', 'BREVO_API_URL', 'BREVO_API_KEY_IRENE'} - set(env):
                os.environ.pop(name, None)
            return runpy.run_path(os.path.join(settings.BASE_DIR, 'gartenberg', 'settings.py'))

    def test_adresse_je_umgebung(self):
        real = 'https://api.brevo.com/v3'
        for env, url in (({}, real), ({'JUNTAGRICO_DEBUG': 'True'}, ''), ({'JUNTAGRICO_STAGING': '1'}, ''),
                         ({'JUNTAGRICO_DEBUG': 'True', 'BREVO_API_URL': 'http://stub'}, 'http://stub'),
                         ({'JUNTAGRICO_STAGING': '1', 'BREVO_API_URL': real}, real)):
            with self.subTest(env=env):
                self.assertEqual(self.load(**env)['BREVO_API_URL'], url)

    def test_schluessel(self):
        loaded = self.load(BREVO_API_KEY_IRENE=' abc\n')
        self.assertEqual(loaded['BREVO_API_KEYS']['irene'], 'abc')
        self.assertEqual(set(loaded['BREVO_API_KEYS']), {name for name, _ in BrevoAccount.ACCOUNT_CHOICES})


class ModelTest(BrevoTestBase):
    def account(self, **kwargs):
        return BrevoAccount(**{'account': 'irene', 'main_list': 1, 'co_list': 2, 'no_subscription_list': 3, **kwargs})

    def test_freiwillige_listen_und_standardwerte(self):
        account = self.account()
        account.full_clean()
        account.save()
        self.assertEqual((account.active, account.delete_unlisted, account.interested_list), (False, False, None))

    def test_pflichtangaben(self):
        for field in ('main_list', 'co_list', 'no_subscription_list'):
            for value in (None, 0):
                with self.subTest(field=field, value=value), self.assertRaises(ValidationError) as caught:
                    self.account(**{field: value}).full_clean()
                self.assertEqual(set(caught.exception.message_dict), {field})

    def test_nummer_doppelt(self):
        for field, number in (('co_list', 1), ('interested_list', 3), ('interested_manual_list', 1)):
            with self.subTest(field=field), self.assertRaises(ValidationError) as caught:
                self.account(**{field: number}).full_clean()
            self.assertEqual(set(caught.exception.message_dict), {field})

    def test_konto_nur_einmal(self):
        self.account().save()
        with self.assertRaises(ValidationError):
            self.account().full_clean()

    def test_geschuetzte_adressen(self):
        address = BrevoProtectedAddress(address='Tessa@E2E-test.local')
        address.full_clean()
        address.save()
        address.refresh_from_db()
        self.assertEqual(address.address, 'tessa@e2e-test.local')
        address.full_clean()
        for value in ('TESSA@e2e-test.local', 'tessa', ''):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                BrevoProtectedAddress(address=value).full_clean()


class AdminTest(BrevoTestBase):
    LIST_URL = reverse('admin:gartenberg_brevoaccount_changelist')
    ADD_URL = reverse('admin:gartenberg_brevoaccount_add')

    def login(self, *permissions):
        user = make_member('Karin', 'karin@e2e-test.local').user
        user.is_staff = True
        user.save()
        user.user_permissions.set(Permission.objects.filter(codename__in=permissions))
        self.client.force_login(user)

    def post(self, **data):
        return self.client.post(self.ADD_URL, {
            'account': 'irene', 'main_list': 1, 'co_list': 2, 'no_subscription_list': 3, **data})

    def test_erfassen(self):
        self.login('add_brevoaccount', 'view_brevoaccount')
        self.assertContains(self.post(co_list=1), 'bereits für eine andere Liste hinterlegt')
        self.assertRedirects(self.post(), self.LIST_URL)
        account = BrevoAccount.objects.get()
        self.assertEqual((account.account, account.interested_list, account.active), ('irene', None, False))

    def test_schluessel_erscheint_nirgends(self):
        self.login('view_brevoaccount', 'change_brevoaccount', 'add_brevoaccount')
        account = self.set_up_account()
        detail_url = reverse('admin:gartenberg_brevoaccount_change', args=[account.pk])
        for url, text in ((self.LIST_URL, 'BREVO_API_KEY_GARTENBERG ist gesetzt'),
                          (detail_url, 'BREVO_API_KEY_GARTENBERG ist gesetzt'), (self.ADD_URL, 'BREVO_API_KEY_IRENE')):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, text)
                self.assertNotContains(response, KEYS['gartenberg'])
        with override_settings(BREVO_API_KEYS={'gartenberg': '', 'irene': ''}):
            self.assertContains(self.client.get(detail_url), 'ist nicht gesetzt')

    def test_ohne_berechtigung(self):
        self.login('view_contact_sync')
        for url in (self.LIST_URL, self.ADD_URL, reverse('admin:gartenberg_brevoprotectedaddress_changelist')):
            self.assertEqual(self.client.get(url).status_code, 403)


class SetupTest(BrevoTestBase):
    """Konto aktivieren, unvollständige Einrichtung und Testumgebungen: Brevo darf dabei nie angesprochen werden."""
    def setUp(self):
        super().setUp()

        def forbidden(*args):
            raise AssertionError(f'Anfrage an Brevo: {args}')
        self.brevo.request = forbidden
        self.log = mock.Mock()

    def test_nichts_eingerichtet(self):
        with override_settings(BREVO_API_KEYS={'gartenberg': '', 'irene': ''}):
            self.assertEqual(sync_contacts(self.log), 'Kein Konto eingerichtet.')
            self.assertEqual(preview_contacts(self.log), 'Kein Konto eingerichtet.')
            self.assertEqual(report_blocked_contacts(self.log), 'Das Konto GartenBerg ist nicht eingerichtet.')

    @override_settings(BREVO_API_KEYS={'gartenberg': '', 'irene': ''})
    def test_schluessel_verschwunden(self):
        self.set_up_account()
        for job in (sync_contacts, preview_contacts, report_blocked_contacts):
            with self.subTest(job=job.__name__), self.assertRaisesMessage(
                    Exception, 'Umgebungsvariable BREVO_API_KEY_GARTENBERG fehlt'):
                job(self.log)

    @override_settings(BREVO_API_KEYS={'gartenberg': '', 'irene': ''})
    def test_inaktiv_ohne_schluessel(self):
        self.set_up_account(active=False)
        self.assertEqual(sync_contacts(self.log), 'GartenBerg: inaktiv.')

    def test_schluessel_ohne_konto(self):
        with override_settings(BREVO_API_KEYS={'gartenberg': '', 'irene': KEYS['irene']}):
            with self.assertRaisesMessage(Exception, 'BREVO_API_KEY_IRENE ist gesetzt, aber das Konto fehlt') as caught:
                sync_contacts(self.log)
        self.assertNotIn(KEYS['irene'], str(caught.exception))

    def test_inaktive_konten(self):
        for account in KEYS:
            self.set_up_account(account, active=False)
        self.assertEqual(sync_contacts(self.log), 'GartenBerg: inaktiv. Irene: inaktiv.')
        self.assertEqual(report_blocked_contacts(self.log), 'Das Konto GartenBerg ist inaktiv.')

    @override_settings(BREVO_API_URL='')
    def test_testumgebung(self):
        for account in KEYS:
            self.set_up_account(account)
        for job in (sync_contacts, preview_contacts, report_blocked_contacts):
            self.assertEqual(job(self.log), 'Brevo ist in dieser Umgebung abgeschaltet.')
