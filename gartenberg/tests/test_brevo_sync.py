"""Abgleich der Verteilerlisten bei Brevo (openspec: brevo-contact-sync)."""
import re

import requests
from django.contrib.auth.models import Group, Permission, User
from django.core import mail
from django.test import SimpleTestCase, override_settings
from django.utils import timezone
from juntagrico.entity.member import Member

from gartenberg.brevo.client import Contact
from gartenberg.brevo.sync import Kind, plan
from gartenberg.brevo.targets import Person, Role
from gartenberg.jobs import registry
from gartenberg.jobs.runner import run_job
from gartenberg.models import BrevoProtectedAddress, JobRun
from gartenberg.tests.brevo_fake import (
    CO, INTERESTED, KEYS, MAIN, MANUAL, NO_SUBSCRIPTION, OTHER, BrevoTestBase, broken_mail, response,
)
from gartenberg.tests.test_brevo_targets import MemberFixtures

LISTS = {Role.MAIN: MAIN, Role.CO: CO, Role.NO_SUBSCRIPTION: NO_SUBSCRIPTION, Role.INTERESTED: INTERESTED}
ANNA = 'anna@e2e-test.local'


def contact(*list_ids, email=ANNA, first_name='Anna', last_name='Muster', blocked=False, pk=5):
    return Contact(pk, email, first_name, last_name, frozenset(list_ids), blocked)


def people(role=Role.MAIN, email=ANNA):
    return {email: Person(3, 'Anna', 'Muster', email, role)}


class PlanTest(SimpleTestCase):
    """Jede Zeile der Tabelle in design.md, ohne HTTP."""
    def plan(self, contacts, persons=None, lists=LISTS, **kwargs):
        return plan(lists, contacts, persons or {}, **kwargs)

    def assertPlan(self, contacts, persons=None, expected=(), **kwargs):
        result = self.plan(contacts, persons, **kwargs)
        self.assertEqual([(c.kind, set(c.add), set(c.remove)) for c in result.changes], list(expected))
        return result

    def test_fehlt(self):
        change, = self.assertPlan([], people(), [(Kind.CREATE, {MAIN}, set())]).changes
        self.assertEqual((change.email, change.first_name, change.last_name), (ANNA, 'Anna', 'Muster'))
        self.assertEqual(change.log_line, 'Mitglied 3: neu angelegt in Hauptbezüger')

    def test_stimmt_bereits(self):
        self.assertPlan([contact(MAIN, OTHER, MANUAL)], people())

    def test_vorhanden_ohne_die_liste(self):
        change, = self.assertPlan([contact(OTHER)], people(), [(Kind.UPDATE, {MAIN}, set())]).changes
        self.assertIsNone(change.attributes)

    def test_listenwechsel_ist_eine_aenderung_am_selben_kontakt(self):
        change, = self.assertPlan([contact(MAIN, OTHER, blocked=True)], people(Role.NO_SUBSCRIPTION),
                                  [(Kind.UPDATE, {NO_SUBSCRIPTION}, {MAIN})]).changes
        self.assertEqual(change.log_line, 'Mitglied 3, Brevo 5: in Genossenschafter ohne Abo aufgenommen, '
                                          'aus Hauptbezüger entfernt')

    def test_auf_mehreren_abgeglichenen_listen(self):
        self.assertPlan([contact(MAIN, CO, INTERESTED)], people(), [(Kind.UPDATE, set(), {CO, INTERESTED})])

    def test_name(self):
        change, = self.assertPlan([contact(MAIN, last_name='Alt')], people(), [(Kind.UPDATE, set(), set())]).changes
        self.assertEqual(change.attributes, {'VORNAME': 'Anna', 'NACHNAME': 'Muster'})
        self.assertEqual((change.former_name, change.description), ('Anna Alt', 'Name angepasst'))
        change, = self.plan([contact(MAIN, first_name='', last_name='')], people()).changes
        self.assertEqual(change.former_name, 'ohne Name')

    def test_andere_schreibweise(self):
        upper = Contact.from_json({'id': 5, 'email': 'Anna@E2E-Test.local', 'listIds': [MAIN], 'emailBlacklisted': False,
                                   'attributes': {'VORNAME': 'Anna', 'NACHNAME': 'Muster'}})
        self.assertPlan([upper], people())

    def test_gehoert_nicht_mehr_dazu_und_steht_auf_fremder_liste(self):
        for other in (OTHER, MANUAL):
            self.assertPlan([contact(MAIN, other)], people(None), [(Kind.REMOVE, set(), {MAIN})], delete_unlisted=True)

    def test_letzte_liste(self):
        change, = self.assertPlan([contact(CO)], people(None), [(Kind.DELETE, set(), set())]).changes
        self.assertEqual(change.log_line, 'Mitglied 3, Brevo 5: gelöscht, bisher in Nebenbezüger')
        change, = self.assertPlan([contact(CO)], {}, [(Kind.DELETE, set(), set())]).changes
        self.assertEqual(change.log_line, 'Brevo 5: gelöscht, bisher in Nebenbezüger')

    def test_ohne_liste(self):
        self.assertPlan([contact()], delete_unlisted=False)
        self.assertPlan([contact()], expected=[(Kind.DELETE, set(), set())], delete_unlisted=True)

    def test_nur_fremde_liste(self):
        self.assertPlan([contact(OTHER)], delete_unlisted=True)
        self.assertPlan([contact(MANUAL)], delete_unlisted=True)

    def test_konto_ohne_interessiertenliste(self):
        lists = {role: number for role, number in LISTS.items() if role != Role.INTERESTED}
        self.assertPlan([], people(Role.INTERESTED), lists=lists)
        self.assertPlan([contact(MAIN)], people(Role.INTERESTED), [(Kind.DELETE, set(), set())], lists=lists)

    def test_ohne_brauchbare_adresse_unveraendert(self):
        self.assertPlan([contact(email=''), contact(MAIN, email='41791112233@mailin-sms.com')], delete_unlisted=True)

    def test_geschuetzt(self):
        protected = {'protected': {ANNA}}
        result = self.assertPlan([contact(MAIN)], {}, [(Kind.REMOVE, set(), {MAIN})], **protected)
        self.assertEqual(result.protected, ['Brevo 5'])
        result = self.assertPlan([contact()], people(None), delete_unlisted=True, **protected)
        self.assertEqual(result.protected, ['Mitglied 3, Brevo 5'])
        # Ohne den Schutz bliebe er ebenfalls bestehen, darum zählt er nicht als geschützt
        for contacts, persons in (([contact()], {}), ([contact(OTHER)], {}), ([contact(MAIN)], people())):
            self.assertEqual(self.plan(contacts, persons, **protected).protected, [])


class SyncTestBase(MemberFixtures, BrevoTestBase):
    def setUp(self):
        super().setUp()
        self.today = timezone.localdate()
        # Nur Schlüssel der erfassten Konten: Ein Schlüssel ohne Konto ist ein Fehler
        self.keys = dict.fromkeys(KEYS, '')
        overridden = override_settings(BREVO_API_KEYS=self.keys)
        overridden.enable()
        self.addCleanup(overridden.disable)

    def set_up_account(self, account='gartenberg', **kwargs):
        self.keys[account] = KEYS[account]
        return super().set_up_account(account, **kwargs)

    def run_sync(self, preview=False, fails=False):
        job = registry.jobs['brevo-sync']
        if fails:
            with self.assertLogs('gartenberg', 'ERROR'):
                run = run_job(job, preview=preview)
        else:
            run = run_job(job, preview=preview)
        self.assertEqual(run.status, JobRun.FAILED if fails else JobRun.SUCCEEDED, run.result)
        self.assertNoPersonalData(run)
        return run

    def assertNoPersonalData(self, run):
        text = run.log + run.result
        self.assertNotIn('@', text)
        for name in set(Member.objects.values_list('first_name', flat=True)) | {'Muster', *KEYS.values()}:
            self.assertNotIn(name, text)

    def lines(self, run):
        """Ablauf ohne Uhrzeiten."""
        return [line[9:] for line in run.log.splitlines()]

    def recipient(self, first_name='Rita'):
        """Mitglied mit Berechtigung, das selbst auf keine Liste gehört."""
        member = self.member(first_name)
        member.user.user_permissions.add(Permission.objects.get(codename='view_contact_sync'))
        return member

    def reports(self):
        return [message for message in mail.outbox if 'Kontaktsync' in message.subject]

    def in_sync(self, account, *members, list_id=MAIN):
        """Kontakte, die dem Sollbestand bereits entsprechen."""
        for member in members:
            account.add(member.email, list_id, first_name=member.first_name, last_name=member.last_name)


class SyncTest(SyncTestBase):
    def test_beide_konten_und_zweiter_lauf_ohne_aenderung(self):
        for account in KEYS:
            self.set_up_account(account)
        main, co, share, former = (self.member(name) for name in ('Anna', 'Beat', 'Carla', 'Doris'))
        self.subscribe(main, co)
        self.share(share)
        self.subscribe(former, end=-1)
        self.gb.add('fremd@e2e-test.local', MAIN)
        self.gb.add('ohne@e2e-test.local')
        self.irene.add('ohne@e2e-test.local')

        run = self.run_sync()
        for account in (self.gb, self.irene):
            self.assertEqual([account.on_list(number) for number in (MAIN, CO, NO_SUBSCRIPTION)],
                             [[main.email], [co.email], [share.email]])
        self.assertEqual((self.gb.on_list(INTERESTED), self.irene.on_list(INTERESTED)), ([former.email], []))
        self.assertIsNone(self.gb.find('ohne@e2e-test.local'))
        self.assertIsNotNone(self.irene.find('ohne@e2e-test.local'))
        self.assertIn('GartenBerg: 4 neu, 0 geändert, 0 entfernt, 2 gelöscht, 0 geschützt. '
                      'Irene: 3 neu, 0 geändert, 0 entfernt, 0 gelöscht, 0 geschützt.', run.result)

        self.brevo.requests.clear()
        mail.outbox.clear()
        self.assertIn('GartenBerg: 0 neu, 0 geändert', self.run_sync().result)
        self.assertEqual(self.brevo.writes, [])
        self.assertEqual(mail.outbox, [])

    def test_blockierter_kontakt_wechselt_die_liste(self):
        self.set_up_account()
        anna = self.member('Anna')
        self.share(anna)
        self.subscribe(anna, end=-1)
        self.subscribe(self.member('Beat'))
        contact_id = self.gb.add(anna.email, MAIN, OTHER, blocked=True)
        self.run_sync()
        contact = self.gb.contacts[contact_id]
        self.assertEqual((contact['listIds'], contact['emailBlacklisted'], contact['attributes']['ORT']),
                         ([NO_SUBSCRIPTION, OTHER], True, 'Aarau'))

    def test_geschuetzte_adressen(self):
        self.set_up_account()
        self.in_sync(self.gb, beat := self.member('Beat'))
        self.subscribe(beat)
        for name in ('tessa', 'theo'):
            BrevoProtectedAddress.objects.create(address=f'{name}@e2e-test.local')
        unlisted, listed = self.gb.add('Tessa@e2e-test.local'), self.gb.add('theo@e2e-test.local', MAIN)
        run = self.run_sync()
        self.assertEqual((self.gb.contacts[unlisted]['listIds'], self.gb.contacts[listed]['listIds']), ([], []))
        self.assertIn('0 gelöscht, 2 geschützt', run.result)
        self.assertIn(f'GartenBerg: Brevo {unlisted}: geschützt, nicht gelöscht', self.lines(run))

    def test_ein_konto_schlaegt_fehl(self):
        for account in KEYS:
            self.set_up_account(account)
        self.subscribe(self.member('Anna'))
        with self.settings(BREVO_API_KEYS={**KEYS, 'gartenberg': 'falsch'}):
            run = self.run_sync(fails=True)
        self.assertEqual(self.irene.on_list(MAIN), [ANNA])
        self.assertIn('GET /contacts/lists: 401 unauthorized', run.result)
        self.assertRegex(run.result, r'^GartenBerg: .*401.* Irene: 1 neu')
        for text in (run.result, mail.outbox[-1].body):
            self.assertNotIn('falsch', text)

    def test_unerwarteter_fehler_haelt_das_andere_konto_nicht_auf(self):
        for account in KEYS:
            self.set_up_account(account)
        self.subscribe(self.member('Anna'))

        def broken(*args):
            raise RuntimeError(f'Kaputt bei {ANNA}')
        self.gb.handle = broken
        self.assertIn('unerwarteter Fehler RuntimeError', self.run_sync(fails=True).result)
        self.assertEqual(self.irene.on_list(MAIN), [ANNA])


class CheckFirstTest(SyncTestBase):
    """Prüfung vor der ersten Änderung"""
    def setUp(self):
        super().setUp()
        self.set_up_account()
        self.gb.add('fremd@e2e-test.local', MAIN)

    def assertNothingChanged(self, *texts):
        run = self.run_sync(fails=True)
        self.assertEqual(self.brevo.writes, [])
        for text in texts:
            self.assertIn(text, run.result)

    def test_liste_fehlt(self):
        self.subscribe(self.member('Anna'))
        for number, label in ((CO, 'Nebenbezüger'), (MANUAL, 'Interessierte (manuell)')):
            with self.subTest(label):
                name = self.gb.lists.pop(number)
                self.assertNothingChanged(f'{label} ({number})', f'{MAIN} GB Haupt')
                self.gb.lists[number] = name

    def test_keine_hauptbezueger(self):
        self.subscribe(self.member('Anna'), end=-1)
        self.assertNothingChanged('keinen einzigen Hauptbezüger')

    def test_kontakte_nicht_vollstaendig_lesbar(self):
        self.subscribe(self.member('Anna'))
        self.brevo.intercept = lambda method, path, body: (
            response(200, {'count': 2, 'contacts': []}) if path == '/contacts' and method == 'GET' else None)
        self.assertNothingChanged('0 statt 2 Einträge')


class FailureTest(SyncTestBase):
    """Fehler bei einzelnen Kontakten, Unterbruch und Bericht darüber"""
    def setUp(self):
        super().setUp()
        self.set_up_account()
        self.members = [self.member(name) for name in ('Anna', 'Beat', 'Carla')]
        for member in self.members:
            self.subscribe(member)

    def reject(self, email):
        self.brevo.intercept = lambda method, path, body: (
            response(400, {'code': 'invalid_parameter', 'message': f'Invalid email {email}'})
            if method == 'POST' and body['email'] == email else None)

    def test_eine_adresse_wird_abgewiesen(self):
        anna, beat, carla = self.members
        self.recipient()
        self.reject(beat.email)
        run = self.run_sync(fails=True)
        self.assertEqual(self.gb.on_list(MAIN), [anna.email, carla.email])
        self.assertIn('2 neu, 0 geändert, 0 entfernt, 0 gelöscht, 0 geschützt, 1 Fehler: '
                      'POST /contacts: 400 invalid_parameter.', run.result)
        self.assertIn(f'GartenBerg: Mitglied {beat.pk}: neu angelegt in Hauptbezüger – fehlgeschlagen '
                      '(POST /contacts: 400 invalid_parameter)', self.lines(run))
        report, = self.reports()
        self.assertIn(anna.email, report.body)
        self.assertIn(carla.email, report.body)
        self.assertNotIn(beat.email, report.body)
        failure, = [message for message in mail.outbox if message is not report]
        self.assertNotIn(beat.email, failure.body)

    def test_unterbruch(self):
        anna, beat, carla = self.members

        def interrupt(method, path, body):
            if len(self.brevo.writes) > 2:
                raise requests.ConnectionError(f'Verbindung getrennt bei {ANNA}')
        self.brevo.intercept = interrupt
        run = self.run_sync(fails=True)
        self.assertEqual(self.gb.on_list(MAIN), [anna.email, beat.email])
        lines = self.lines(run)
        self.assertRegex(lines[0], rf'^GartenBerg: Mitglied {anna.pk}: neu angelegt in Hauptbezüger \(Brevo \d+\)$')
        self.assertRegex(lines[1], rf'Mitglied {beat.pk}: neu angelegt')
        self.assertIn('fehlgeschlagen (POST /contacts: ConnectionError)', lines[2])
        self.assertIn('1 Änderungen nicht ausgeführt', lines[3])

        self.brevo.intercept = lambda *args: None
        self.run_sync()
        self.assertEqual(self.gb.on_list(MAIN), [member.email for member in self.members])

    def test_bei_zwei_fehlerhaften_konten_eine_fehlermail(self):
        self.set_up_account('irene')
        self.reject(ANNA)
        run = self.run_sync(fails=True)
        failure, = mail.outbox
        self.assertEqual(failure.to, ['info@e2e-test.local'])
        self.assertEqual(run.result.count('1 Fehler'), 2)

    def test_viele_gruende_werden_gekuerzt(self):
        for index in range(7):
            self.gb.add(f'k{index}@e2e-test.local', MAIN)
        self.brevo.intercept = lambda method, path, body: response(400) if method == 'DELETE' else None
        run = self.run_sync(fails=True)
        self.assertIn('7 Fehler', run.result)
        self.assertIn('und 2 weitere', run.result)
        self.assertEqual(run.log.count('DELETE /contacts/'), 7)

    def test_bericht_nicht_versendet(self):
        self.recipient()
        with broken_mail():
            run = self.run_sync(fails=True)
        self.assertEqual(len(self.gb.on_list(MAIN)), 3)
        self.assertIn('3 neu', run.result)
        self.assertIn('Mail nicht versendet (OSError)', run.result)


class ReportTest(SyncTestBase):
    """Änderungsbericht und Empfänger"""
    def test_beide_konten_in_einer_mail(self):
        for account in KEYS:
            self.set_up_account(account)
        self.recipient()
        anna = self.member('Anna', "O'Neill")
        beat = self.member('Beat', 'Neu')
        for member in (anna, beat):
            self.subscribe(member)
        self.in_sync(self.irene, beat)
        self.gb.add(beat.email, CO, first_name='Beat', last_name='Alt')
        deleted = self.gb.add('gerd@e2e-test.local', CO, first_name='Gerd', last_name='Weg')
        run = self.run_sync()
        message, = self.reports()
        self.assertEqual(message.to, ['rita@e2e-test.local'])
        gb, irene = message.body.split('Konto Irene')
        self.assertIn(f"Neu:\n- Anna O'Neill, {anna.email}: neu angelegt in Hauptbezüger", gb)
        self.assertIn(f'Geändert:\n- Beat Neu, {beat.email}: in Hauptbezüger aufgenommen, aus Nebenbezüger entfernt, '
                      'Name angepasst (bisher Beat Alt)', gb)
        self.assertIn('Gelöscht:\n- Gerd Weg, gerd@e2e-test.local: gelöscht, bisher in Nebenbezüger', gb)
        self.assertNotIn('Entfernt:', gb)
        self.assertIn(anna.email, irene)
        self.assertNotIn(beat.email, irene)
        self.assertIn(f'GartenBerg: Brevo {deleted}: gelöscht, bisher in Nebenbezüger', self.lines(run))
        self.assertRegex(self.lines(run)[-1], r'^Mail an Mitglied \d+$')

    def test_empfaenger(self):
        self.set_up_account()
        self.subscribe(self.member('Neu'))
        group = Group.objects.create(name='Sync')
        group.permissions.add(Permission.objects.get(codename='view_contact_sync'))
        self.recipient('Rita')
        self.member('Beat').user.groups.add(group)
        User.objects.filter(pk=self.member('Doris').user.pk).update(is_superuser=True)
        Member.objects.filter(pk=self.recipient('Fritz').pk).update(
            cancellation_date=self.today, deactivation_date=self.today)
        User.objects.filter(pk=self.recipient('Gina').user.pk).update(is_active=False)
        run = self.run_sync()
        self.assertEqual(sorted(message.to[0] for message in self.reports()), ['beat@e2e-test.local', 'rita@e2e-test.local'])
        self.assertTrue(all(len(message.to) == 1 for message in self.reports()))
        self.assertIn('Mail an 2 Empfänger', run.result)

    def test_niemand_zugewiesen(self):
        self.set_up_account()
        self.subscribe(self.member('Anna'))
        run = self.run_sync()
        self.assertEqual(self.gb.on_list(MAIN), [ANNA])
        self.assertIn('niemandem zugewiesen', run.result)
        self.assertIn('Empfänger fehlen', run.log)
        self.assertEqual(mail.outbox, [])


class PreviewTest(SyncTestBase):
    """Vorschau"""
    def test_gleicher_stand(self):
        for account in KEYS:
            self.set_up_account(account, active=False)
        self.subscribe(anna := self.member('Anna'))
        for account in (self.gb, self.irene):
            self.in_sync(account, anna)
        run = self.run_sync(preview=True)
        self.assertRegex(run.result, r'^GartenBerg: 0 Änderungen \(.*\)\. Irene: 0 Änderungen \(.*\)\.$')
        self.assertEqual(run.log, '')

    def test_nennt_genau_was_der_abgleich_tut(self):
        account = self.set_up_account(active=False)
        rita = self.recipient()
        anna, beat = self.member('Anna'), self.member('Beat')
        for member in (anna, beat):
            self.subscribe(member)
        self.gb.add(beat.email, CO, first_name='Beat', last_name='Alt')
        self.gb.add('fremd@e2e-test.local', MAIN)
        self.gb.add('fremd2@e2e-test.local', MAIN, OTHER)
        self.gb.add('tessa@e2e-test.local')
        BrevoProtectedAddress.objects.create(address='tessa@e2e-test.local')

        preview = self.run_sync(preview=True)
        self.assertEqual(self.brevo.writes, [])
        self.assertEqual(mail.outbox, [])
        self.assertIn('GartenBerg: 4 Änderungen (1 neu, 1 geändert, 1 entfernt, 1 gelöscht, 1 geschützt)', preview.result)

        account.active = True
        account.save()
        run = self.run_sync()
        # Die Id bei Brevo entsteht erst beim Anlegen
        executed = [re.sub(r' \(Brevo \d+\)$', '', line) for line in self.lines(run)]
        self.assertEqual(executed, [*self.lines(preview), f'Mail an Mitglied {rita.pk}'])
        self.assertIn('1 neu, 1 geändert, 1 entfernt, 1 gelöscht, 1 geschützt', run.result)

    def test_fehler(self):
        self.set_up_account(active=False)
        self.subscribe(self.member('Anna'))
        del self.gb.lists[MAIN]
        self.assertIn(f'Hauptbezüger ({MAIN})', self.run_sync(preview=True, fails=True).result)
