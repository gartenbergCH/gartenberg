"""Blockierte Kontakte bei Brevo: Seite und Meldung (openspec: brevo-blocked-contacts)."""
import re
from unittest import mock

import requests
from django.contrib.auth.models import Permission, User
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from gartenberg.jobs import registry
from gartenberg.jobs.runner import run_due_jobs, run_job
from gartenberg.models import JobRun
from gartenberg.tests.brevo_fake import CO, INTERESTED, MAIN, MANUAL, OTHER, BrevoTestBase, broken_mail
from gartenberg.tests.test_brevo_targets import MemberFixtures


def unreachable(method, path, body):
    raise requests.ConnectionError('api.brevo.com')


class BlockedTestBase(MemberFixtures, BrevoTestBase):
    def user(self, first_name='Rita', permission=True, superuser=False):
        user = self.member(first_name).user
        if permission:
            user.user_permissions.add(Permission.objects.get(codename='view_contact_sync'))
        User.objects.filter(pk=user.pk).update(is_superuser=superuser)
        return User.objects.get(pk=user.pk)


class PageTest(BlockedTestBase):
    URL = '/manage/contact-sync'

    def open(self, **kwargs):
        self.client.force_login(self.user(**kwargs))
        return self.client.get(self.URL)

    def rows(self, response):
        return [re.sub(r'\s+', ' ', re.sub(r'<.*?>', ' ', row)).strip() for row in
                re.findall(r'<tr data-contact.*?</tr>', response.content.decode(), re.S)]

    def test_uebersicht(self):
        self.set_up_account(active=False)
        pk = self.gb.add('zoe@e2e-test.local', MAIN, OTHER, first_name='Zoe', last_name='Abt', blocked=True)
        self.gb.add('beat@e2e-test.local', CO, first_name='Beat', last_name='Kunz', blocked=True)
        self.gb.add('ohne@e2e-test.local', blocked=True)
        self.gb.add('frei@e2e-test.local', MAIN)
        self.irene.add('irene@e2e-test.local', MAIN, blocked=True)
        response = self.open()
        self.assertEqual(self.rows(response), [
            'Zoe Abt zoe@e2e-test.local GB Haupt, Newsletter Kontakt bei Brevo',
            'Beat Kunz beat@e2e-test.local GB Neben Kontakt bei Brevo'])
        self.assertContains(response, f'https://app.brevo.com/contact/index/{pk}')
        self.assertContains(response, '2 Kontakte sind bei Brevo blockiert')
        self.assertEqual(self.brevo.writes, [])

    def test_niemand_blockiert(self):
        self.set_up_account()
        self.gb.add('ohne@e2e-test.local', blocked=True)
        self.assertContains(self.open(), 'Es gibt keine blockierten Kontakte.')

    def assertHint(self, response, hint):
        self.assertContains(response, f'id="contact-sync-{hint}"')
        for text in ('<table', 'keine blockierten Kontakte', 'contact-sync-count', 'ConnectionError', 'BREVO_API'):
            self.assertNotContains(response, text)

    def test_brevo_antwortet_nicht(self):
        self.set_up_account()
        self.brevo.intercept = unreachable
        with self.assertLogs('gartenberg.views', 'WARNING'):
            self.assertHint(self.open(), 'failed')
        self.assertEqual(len(self.brevo.requests), 1)
        self.sleep.assert_not_called()

    def test_nicht_eingerichtet(self):
        self.assertHint(self.open(), 'not-set-up')  # Schlüssel ohne Einstellungen
        for active in (False, True):
            account = self.set_up_account(active=active)
            with self.subTest(active=active), override_settings(BREVO_API_KEYS={'gartenberg': '', 'irene': ''}):
                self.assertHint(self.client.get(self.URL), 'not-set-up')
            account.delete()
        self.assertEqual(self.brevo.requests, [])

    def test_testumgebung(self):
        self.set_up_account()
        with override_settings(BREVO_API_URL=''):
            self.assertHint(self.open(), 'disabled')

    def test_menue_und_zugriff(self):
        self.set_up_account()
        for name, kwargs, allowed in (('Rita', {}, True), ('Sam', {'permission': False, 'superuser': True}, True),
                                      ('Tom', {'permission': False}, False)):
            with self.subTest(name):
                self.assertEqual(self.open(first_name=name, **kwargs).status_code, 200 if allowed else 403)
                home = self.client.get('/', follow=True)
                self.assertEqual('menu-contact-sync' in home.content.decode(), allowed)

    def test_nicht_angemeldet(self):
        self.assertRedirects(self.client.get(self.URL), f'/accounts/login/?next={self.URL}')


class ReportTest(BlockedTestBase):
    def run_report(self, status=JobRun.SUCCEEDED):
        job = registry.jobs['brevo-blocked']
        if status == JobRun.FAILED:
            with self.assertLogs('gartenberg', 'ERROR'):
                run = run_job(job)
        else:
            run = run_job(job)
        self.assertEqual(run.status, status, run.result)
        for text in ('@', 'Muster', 'Anna'):
            self.assertNotIn(text, run.log + run.result)
        return run

    def test_taeglich_solange_blockiert(self):
        self.set_up_account()
        self.user()
        anna = self.member('Anna')
        pk = self.gb.add(anna.email, MAIN, blocked=True)
        self.run_report()
        run = self.run_report()
        self.assertEqual(len(mail.outbox), 2)
        for message in mail.outbox:
            self.assertEqual(message.to, ['rita@e2e-test.local'])
            self.assertIn(f'- Anna Muster, {anna.email}\n  Listen: GB Haupt\n  https://app.brevo.com/contact/index/{pk}',
                          message.body)
            self.assertIn(reverse('contact-sync'), message.body)
        self.assertEqual(run.result, '1 blockierte Kontakte. Mail an 1 Empfänger.')
        self.assertIn(f'Mitglied {anna.pk}, Brevo {pk}: blockiert\n', run.log)

    def test_ohne_adresse(self):
        self.set_up_account()
        self.user()
        pk = self.gb.add(None, MAIN, blocked=True)
        run = self.run_report()
        self.assertIn('ohne E-Mail-Adresse', mail.outbox[0].body)
        self.assertIn(f'https://app.brevo.com/contact/index/{pk}', mail.outbox[0].body)
        self.assertRegex(run.log, rf'^\S+ Brevo {pk}: blockiert\n')

    def test_ausnahmelisten(self):
        self.set_up_account()
        self.user()
        for name, lists in (('neben', [CO]), ('interessiert', [CO, INTERESTED, MANUAL]), ('haupt', [INTERESTED, MAIN]),
                            ('fremd', [CO, OTHER]), ('ohne', [])):
            self.gb.add(f'{name}@e2e-test.local', *lists, blocked=True)
        self.gb.add('frei@e2e-test.local', MAIN)
        self.run_report()
        self.assertEqual(sorted(re.findall(r', (\w+)@', mail.outbox[0].body)), ['fremd', 'haupt', 'ohne'])
        self.assertIn('Listen: keine', mail.outbox[0].body)

    def test_nichts_zu_melden(self):
        self.set_up_account()
        self.user()
        self.gb.add('neben@e2e-test.local', CO, blocked=True)
        self.assertEqual(self.run_report().result, 'Keine meldepflichtigen blockierten Kontakte.')
        self.assertEqual(mail.outbox, [])

    def test_inaktives_konto(self):
        self.set_up_account(active=False)
        self.user()
        self.gb.add('haupt@e2e-test.local', MAIN, blocked=True)
        self.assertIn('inaktiv', self.run_report().result)
        self.assertEqual(mail.outbox, [])

    def test_ausnahmeliste_fehlt(self):
        self.set_up_account()
        self.user()
        self.gb.add('haupt@e2e-test.local', MAIN, blocked=True)
        del self.gb.lists[INTERESTED]
        run = self.run_report(JobRun.FAILED)
        self.assertIn(f'Interessierte ({INTERESTED})', run.result)
        failure, = mail.outbox
        self.assertEqual(failure.to, ['info@e2e-test.local'])

    def test_brevo_nicht_erreichbar(self):
        self.set_up_account()
        self.user()
        self.brevo.intercept = unreachable
        self.assertIn('GartenBerg: GET /contacts/lists: ConnectionError', self.run_report(JobRun.FAILED).result)
        self.assertEqual([message.to for message in mail.outbox], [['info@e2e-test.local']])

    def test_mail_nicht_versendet(self):
        self.set_up_account()
        self.user()
        self.gb.add('haupt@e2e-test.local', MAIN, blocked=True)
        with broken_mail():
            self.assertIn('nicht versendet (OSError)', self.run_report(JobRun.FAILED).result)

    def test_zwei_zugewiesene(self):
        self.set_up_account()
        for name in ('Rita', 'Beat'):
            self.user(name)
        ids = [self.gb.add(f'k{index}@e2e-test.local', MAIN, blocked=True) for index in range(3)]
        run = self.run_report()
        self.assertEqual(sorted(message.to for message in mail.outbox), [['beat@e2e-test.local'], ['rita@e2e-test.local']])
        self.assertEqual(run.result, '3 blockierte Kontakte. Mail an 2 Empfänger.')
        for pk in ids:
            self.assertIn(f'Brevo {pk}: blockiert', run.log)

    def test_niemand_zugewiesen(self):
        self.set_up_account()
        self.gb.add('haupt@e2e-test.local', MAIN, blocked=True)
        run = self.run_report()
        self.assertIn('niemandem zugewiesen', run.result)
        self.assertIn('Empfänger fehlen', run.log)
        self.assertEqual(mail.outbox, [])

    def test_beide_aufgaben_ab_sechs_uhr(self):
        self.assertEqual([registry.jobs[name].hour for name in ('brevo-sync', 'brevo-blocked')], [6, 6])

    def test_nach_dem_abgleich_auch_wenn_dieser_fehlschlaegt(self):
        self.set_up_account()
        self.user()
        self.gb.add('haupt@e2e-test.local', MAIN, blocked=True)  # ohne Hauptbezüger schlägt der Abgleich fehl
        noon = timezone.localtime().replace(hour=12)
        with mock.patch('django.utils.timezone.now', return_value=noon), self.assertLogs('gartenberg', 'ERROR'):
            runs = run_due_jobs()
        self.assertEqual([(run.job, run.status) for run in runs if run.job.startswith('brevo')],
                         [('brevo-sync', JobRun.FAILED), ('brevo-blocked', JobRun.SUCCEEDED)])
        self.assertIn('Kontaktsync: blockierte Kontakte', ' '.join(message.subject for message in mail.outbox))
