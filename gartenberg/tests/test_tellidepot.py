"""Abgleich des WhatsApp-Chats mit dem Depot Aarau Telli (openspec: tellidepot-chat)."""
import datetime
import itertools
import re
from unittest import mock

from django.contrib.auth.models import Group, Permission, User
from django.core import mail
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from juntagrico.entity.depot import Depot, DepotCoordinator
from juntagrico.entity.location import Location
from juntagrico.entity.member import Member, SubscriptionMembership
from juntagrico.entity.subs import Subscription, SubscriptionAbsence

from gartenberg.jobs import registry
from gartenberg.jobs.runner import run_job
from gartenberg.models import JobRun, TellidepotChatEntry
from gartenberg.tellidepot import (
    ACTIONS, Action, OutdatedConfirmation, Status, TellidepotMissing, chat_overview, confirm, normalized_number,
    report_open_changes, same_number,
)
from gartenberg.tests.test_assignment_amount import STORAGES

TODAY = datetime.date.today()
MOBILE, NEW_MOBILE = '079 123 45 67', '078 765 43 21'


def day(offset):
    return TODAY + datetime.timedelta(days=offset)


@override_settings(STORAGES=STORAGES, TELLIDEPOT_NAME='Aarau Telli', CONTACTS={'general': 'info@e2e-test.local'})
class TellidepotTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        location = Location.objects.create(name='Aarau')
        cls.telli, cls.frick = (
            Depot.objects.create(name=name, weekday=2, location=location) for name in ('Aarau Telli', 'Frick'))

    def member(self, first_name='Anna', last_name='Muster', mobile=MOBILE, **kwargs):
        return Member.objects.create(**{
            'first_name': first_name, 'last_name': last_name, 'email': f'{first_name.lower()}@e2e-test.local',
            'addr_street': 'Weg 1', 'addr_zipcode': '5000', 'addr_location': 'Aarau', 'phone': '062 111 11 11',
            'mobile_phone': mobile, 'confirmed': True, **kwargs})

    def join(self, *members, start=-30, end=None, depot=None):
        """Abo mit diesen Personen; `end` ist der letzte Tag der Mitgliedschaften, das Abo läuft weiter."""
        subscription = Subscription.objects.create(depot=depot or self.telli, start_date=day(start), activation_date=day(start))
        for member in members:
            SubscriptionMembership.objects.create(
                member=member, subscription=subscription, join_date=day(start),
                leave_date=None if end is None else day(end))
        return subscription

    def telli_member(self, first_name='Anna', **kwargs):
        member = self.member(first_name, **kwargs)
        self.join(member)
        return member

    def leave(self, member, on=-1):
        member.subscriptionmembership_set.update(leave_date=day(on))

    def entry(self, member, number=MOBILE, no_whatsapp=False):
        return TellidepotChatEntry.objects.create(
            member=member, name=member.get_name(), email=member.email, chat_number='' if no_whatsapp else number,
            no_whatsapp=no_whatsapp, confirmed_at=timezone.now())

    def set_mobile(self, member, number):
        Member.objects.filter(pk=member.pk).update(mobile_phone=number)

    def person(self, member, offset=0):
        overview = chat_overview(day(offset))
        return next((p for p in overview.people + overview.to_remove if p.member == member), None)

    def status(self, member, offset=0):
        person = self.person(member, offset)
        return person and person.status

    def confirm(self, member, action, number=None):
        person = self.person(member)
        return confirm(action, person.key, person.number if number is None else number, TODAY)

    def assertRejected(self, *args, **kwargs):
        before = list(TellidepotChatEntry.objects.values())
        with self.assertRaises(OutdatedConfirmation):
            confirm(*args, **kwargs, today=TODAY)
        self.assertEqual(list(TellidepotChatEntry.objects.values()), before)


class EntryTest(TellidepotTestBase):
    def test_genau_nummer_oder_kein_whatsapp(self):
        member = self.member()
        for number, no_whatsapp in (('', False), (MOBILE, True)):
            with self.subTest(number=number), self.assertRaises(IntegrityError), transaction.atomic():
                TellidepotChatEntry.objects.create(
                    member=member, name='Anna', email=member.email, chat_number=number, no_whatsapp=no_whatsapp,
                    confirmed_at=timezone.now())


class NumberTest(TellidepotTestBase):
    def test_gleiche_nummern(self):
        for a, b in (('+41 79 111 22 33', '079 111 22 33'), ('0041791112233', '079/111.22.33'),
                     ('+41 (0)79 111 22 33', '079 111 22 33'), ('0041 (0)79 111 22 33', '0791112233'),
                     ('079-111-22-33', '0791112233'), ('+49 151 1234567', '0049 151 1234567')):
            with self.subTest(a=a):
                self.assertTrue(same_number(a, b))

    def test_verschiedene_nummern(self):
        for a, b in (('+41 79 111 22 33', '079 111 22 34'), ('+49 151 1234567', '0151 1234567'), (None, '0791112233')):
            with self.subTest(a=a):
                self.assertFalse(same_number(a, b))

    def test_ohne_nummer(self):
        self.assertEqual(normalized_number(None), '')

    def test_andere_schreibweise_bleibt_eingetragen(self):
        member = self.telli_member()
        self.entry(member)
        self.set_mobile(member, '+41 (0)79 123 45 67')
        self.assertEqual(self.status(member), Status.ADDED)

    def test_neue_nummer_und_zurueck(self):
        member = self.telli_member()
        self.entry(member)
        self.set_mobile(member, NEW_MOBILE)
        person = self.person(member)
        self.assertEqual((person.status, person.chat_number, person.number), (Status.NUMBER_CHANGED, MOBILE, NEW_MOBILE))
        self.set_mobile(member, MOBILE)
        self.assertEqual(self.status(member), Status.ADDED)

    def test_ohne_brauchbare_mobilnummer_gilt_die_telefonnummer(self):
        for name, mobile in (('Anna', ''), ('Beat', None), ('Carla', '000 000 00 00')):
            with self.subTest(mobile=mobile):
                member = self.telli_member(name, mobile=mobile)
                self.confirm(member, Action.ADD)
                self.assertEqual(TellidepotChatEntry.objects.get(member=member).chat_number, '062 111 11 11')


class MembershipTest(TellidepotTestBase):
    def test_mitbezueger(self):
        anna, beat, other = (self.member(name) for name in ('Anna', 'Beat', 'Carla'))
        self.join(anna, beat)
        self.join(other, depot=self.frick)
        overview = chat_overview(TODAY)
        self.assertEqual([p.member for p in overview.people], [anna, beat])
        self.assertEqual(overview.member_count, 2)

    def test_erster_und_letzter_tag_der_mitgliedschaft(self):
        member = self.member()
        self.join(member, start=-5, end=0)
        self.assertEqual([self.status(member, offset) for offset in (-6, -5, 0, 1)],
                         [None, Status.TO_ADD, Status.TO_ADD, None])

    def test_letzter_tag_des_abos(self):
        member = self.member()
        subscription = self.join(member)
        Subscription.objects.filter(pk=subscription.pk).update(deactivation_date=TODAY)
        self.assertEqual([self.status(member, offset) for offset in (0, 1)], [Status.TO_ADD, None])

    def test_absenz(self):
        member = self.member()
        SubscriptionAbsence.objects.create(subscription=self.join(member), start_date=day(-1), end_date=day(1))
        self.assertEqual(self.status(member), Status.TO_ADD)

    def test_depotwechsel_gilt_erst_nach_dem_anwenden(self):
        member = self.member()
        subscription = self.join(member)
        Subscription.objects.filter(pk=subscription.pk).update(future_depot=self.frick)
        self.assertEqual(self.status(member), Status.TO_ADD)
        Subscription.objects.filter(pk=subscription.pk).update(depot=self.frick, future_depot=None)
        self.assertIsNone(self.status(member))

    def test_beendete_und_laufende_mitgliedschaft(self):
        """Bedingungen verschiedener Mitgliedschaften einer Person dürfen sich nicht vermischen."""
        moved, returned = self.member('Anna'), self.member('Beat')
        self.join(moved, start=-60, end=-31)
        self.join(moved, start=-30, depot=self.frick)
        self.join(returned, start=-60, end=-31)
        self.join(returned, start=-30)
        self.assertEqual([p.member for p in chat_overview(TODAY).people], [returned])


class PauseTest(TellidepotTestBase):
    def setUp(self):
        self.anna = self.member()
        self.join(self.anna, start=-60, end=-10)
        self.join(self.anna, start=20)

    def test_eingetragen_mit_ende_der_pause(self):
        self.entry(self.anna)
        overview = chat_overview(TODAY)
        self.assertEqual([(p.member, p.status, p.paused_until) for p in overview.people],
                         [(self.anna, Status.ADDED, day(19))])
        self.assertEqual((overview.member_count, overview.to_remove), (0, []))
        self.assertIsNone(self.person(self.anna, 20).paused_until)

    def test_nummer_geaendert(self):
        self.entry(self.anna, NEW_MOBILE)
        self.assertEqual(self.status(self.anna), Status.NUMBER_CHANGED)

    def test_kein_whatsapp(self):
        self.entry(self.anna, no_whatsapp=True)
        person = self.person(self.anna)
        self.assertEqual((person.status, person.paused_until), (Status.NO_WHATSAPP, day(19)))

    def test_neumitglied_erst_ab_beginn(self):
        self.assertIsNone(self.status(self.anna))
        self.assertEqual(self.status(self.anna, 20), Status.TO_ADD)

    def test_naechste_mitgliedschaft_zaehlt(self):
        self.entry(self.anna)
        self.anna.subscriptionmembership_set.filter(join_date=day(20)).update(leave_date=day(30))
        self.join(self.anna, start=40)
        self.assertEqual(self.person(self.anna).paused_until, day(19))


class StatusTest(TellidepotTestBase):
    def test_austritt_und_rueckkehr_vor_dem_austragen(self):
        member = self.telli_member()
        self.entry(member)
        self.assertEqual(self.status(member), Status.ADDED)
        self.leave(member)
        self.assertEqual(self.status(member), Status.TO_REMOVE)
        self.assertEqual(chat_overview(TODAY).people, [])
        self.join(member, start=0)
        self.assertEqual(self.status(member), Status.ADDED)

    def test_rueckkehr_nach_dem_austragen(self):
        member = self.telli_member()
        self.entry(member)
        self.leave(member)
        self.confirm(member, Action.REMOVE)
        self.assertIsNone(self.status(member))
        self.join(member, start=0)
        self.assertEqual(self.status(member), Status.TO_ADD)

    def test_kein_whatsapp_und_ausgetreten(self):
        member = self.telli_member()
        self.entry(member, no_whatsapp=True)
        self.leave(member)
        self.assertIsNone(self.status(member))
        self.join(member, start=0)
        self.assertEqual(self.status(member), Status.NO_WHATSAPP)

    def test_gleich_viele_abfragen_bei_mehr_personen(self):
        def add(count, offset):
            for i in range(count):
                self.entry(self.telli_member(f'A{offset + i}'))
                left = self.telli_member(f'B{offset + i}')
                self.entry(left)
                self.leave(left)
                paused = self.member(f'C{offset + i}')
                self.join(paused, start=20)
                self.entry(paused)

        def queries():
            with CaptureQueriesContext(connection) as context:
                overview = chat_overview(TODAY)
                # Zugriff auf alle Angaben, damit nachgeladene Mitglieder auffallen
                people = {(p.key, p.name, p.email, p.number) for p in overview.people + overview.to_remove}
            return len(context), len(people)

        add(2, 0)
        few, count_few = queries()
        add(8, 2)
        many, count_many = queries()
        self.assertEqual((count_few, count_many), (6, 30))
        self.assertEqual(few, many)


class ConfirmTest(TellidepotTestBase):
    def test_eintragen(self):
        member = self.telli_member()
        self.confirm(member, Action.ADD)
        entry = TellidepotChatEntry.objects.get()
        self.assertEqual((entry.member, entry.name, entry.email, entry.chat_number, entry.no_whatsapp),
                         (member, 'Anna Muster', 'anna@e2e-test.local', MOBILE, False))
        self.assertEqual(self.status(member), Status.ADDED)

    def test_kein_whatsapp_und_zurueck(self):
        member = self.telli_member()
        self.confirm(member, Action.MARK_NO_WHATSAPP)
        self.assertEqual(self.status(member), Status.NO_WHATSAPP)
        self.confirm(member, Action.RESET)
        self.assertEqual(self.status(member), Status.TO_ADD)
        self.assertFalse(TellidepotChatEntry.objects.exists())

    def test_nummer_geaendert(self):
        member = self.telli_member()
        self.entry(member)
        self.set_mobile(member, NEW_MOBILE)
        self.confirm(member, Action.CHANGE_NUMBER)
        self.assertEqual(TellidepotChatEntry.objects.get().chat_number, NEW_MOBILE)
        self.assertEqual(self.status(member), Status.ADDED)

    def test_austragen(self):
        member = self.telli_member()
        self.entry(member)
        self.leave(member)
        self.confirm(member, Action.REMOVE)
        self.assertFalse(TellidepotChatEntry.objects.exists())

    def test_nicht_vorgesehene_kombinationen_aendern_nichts(self):
        for i, (status, action) in enumerate(itertools.product(Status, Action)):
            if action in ACTIONS[status]:
                continue
            with self.subTest(status=status, action=action):
                member = self.telli_member(f'P{i}')
                if status != Status.TO_ADD:
                    self.entry(member, NEW_MOBILE if status == Status.NUMBER_CHANGED else MOBILE,
                               no_whatsapp=status == Status.NO_WHATSAPP)
                if status == Status.TO_REMOVE:
                    self.leave(member)
                person = self.person(member)
                self.assertEqual(person.status, status)
                self.assertRejected(action, person.key, person.number)

    def test_bereits_bestaetigt(self):
        member = self.telli_member()
        stale = self.person(member)
        self.confirm(member, Action.ADD)
        self.assertRejected(Action.MARK_NO_WHATSAPP, stale.key, stale.number)

    def test_nummer_inzwischen_geaendert(self):
        member = self.telli_member()
        stale = self.person(member)
        self.set_mobile(member, NEW_MOBILE)
        self.assertRejected(Action.ADD, stale.key, stale.number)
        self.assertEqual(self.status(member), Status.TO_ADD)

    def test_unbekannte_person(self):
        self.assertRejected(Action.ADD, 'member-999999', MOBILE)

    def test_zwei_erste_bestaetigungen_zugleich(self):
        """Beide sehen noch keinen Eintrag; die zweite scheitert an der Eindeutigkeit und überschreibt nichts."""
        member = self.telli_member()
        stale = chat_overview(TODAY)
        self.confirm(member, Action.ADD)
        with mock.patch('gartenberg.tellidepot.chat_overview', return_value=stale):
            self.assertRejected(Action.MARK_NO_WHATSAPP, f'member-{member.pk}', MOBILE)

    def test_fehlendes_depot(self):
        member = self.telli_member()
        Depot.objects.filter(pk=self.telli.pk).update(name='Telli')
        with self.assertRaises(TellidepotMissing):
            confirm(Action.ADD, f'member-{member.pk}', MOBILE, TODAY)


class DeletedMemberTest(TellidepotTestBase):
    def test_bleibt_auszutragen(self):
        member = self.telli_member()
        self.entry(member)
        member.delete()
        person, = chat_overview(TODAY).to_remove
        self.assertEqual((person.name, person.email, person.number), ('Anna Muster', 'anna@e2e-test.local', MOBILE))
        confirm(Action.REMOVE, person.key, person.number, TODAY)
        self.assertFalse(TellidepotChatEntry.objects.exists())

    def test_markierung_verschwindet_beim_taeglichen_lauf(self):
        kept = self.telli_member('Beat')
        self.entry(kept, no_whatsapp=True)
        member = self.telli_member()
        self.entry(member, no_whatsapp=True)
        member.delete()
        self.assertEqual(chat_overview(TODAY).to_remove, [])
        report_open_changes(mock.Mock())
        self.assertEqual(TellidepotChatEntry.objects.get().member, kept)

    def test_markierung_verschwindet_auch_ohne_depot(self):
        member = self.telli_member()
        self.entry(member, no_whatsapp=True)
        member.delete()
        Depot.objects.filter(pk=self.telli.pk).update(name='Telli')
        with self.assertRaises(TellidepotMissing):
            report_open_changes(mock.Mock())
        self.assertFalse(TellidepotChatEntry.objects.exists())


class PageTestBase(TellidepotTestBase):
    URL = '/manage/depot/telli'
    CONFIRM_URL = '/manage/depot/telli/confirm'

    def user(self, first_name='Karin', permission=True, superuser=False):
        user = self.member(first_name).user
        if permission:
            user.user_permissions.add(Permission.objects.get(codename='manage_tellidepot'))
        if superuser:
            User.objects.filter(pk=user.pk).update(is_superuser=True)
        return User.objects.get(pk=user.pk)

    def login(self, *args, **kwargs):
        user = self.user(*args, **kwargs)
        self.client.force_login(user)
        return user

    def post(self, action, person, number=None):
        return self.client.post(self.CONFIRM_URL, {
            'action': action, 'person': person.key, 'number': person.number if number is None else number}, follow=True)


class PageTest(PageTestBase):
    def rows(self, response, table):
        content = response.content.decode()
        body = re.search(rf'<table[^>]*id="{table}".*?<tbody>(.*?)</tbody>', content, re.S)
        return re.findall(r'<tr data-person="([^"]+)">(.*?)</tr>', body[1], re.S) if body else []

    def test_uebersicht(self):
        self.login()
        anna = self.telli_member('Anna')
        gone = self.telli_member('Gerd')
        self.entry(gone)
        self.leave(gone)
        paused = self.member('Paul')
        self.join(paused, start=20)
        self.entry(paused)
        self.set_mobile(gone, NEW_MOBILE)  # massgebend ist die Nummer im Chat

        response = self.client.get(self.URL)
        self.assertRegex(response.content.decode(), r'gehört\s+1 Person\.')
        rows = dict(self.rows(response, 'filter-table'))
        self.assertEqual(list(rows), [f'member-{anna.pk}', f'member-{paused.pk}'])
        for text in ('Anna', 'Muster', 'anna@e2e-test.local', '062 111 11 11', MOBILE, 'Einzutragen',
                     'Im Chat eingetragen', 'Kein WhatsApp'):
            self.assertIn(text, rows[f'member-{anna.pk}'])
        self.assertIn(f'Pause bis {day(19):%d.%m.%Y}', rows[f'member-{paused.pk}'])
        self.assertNotIn('<button', rows[f'member-{paused.pk}'])
        (key, row), = self.rows(response, 'tellidepot-to-remove')
        self.assertEqual(key, f'member-{gone.pk}')
        for text in ('Gerd Muster', MOBILE, 'gerd@e2e-test.local', 'Aus Chat ausgetragen'):
            self.assertIn(text, row)
        self.assertNotIn(NEW_MOBILE, row)

    def test_nummer_geaendert_zeigt_beide(self):
        self.login()
        member = self.telli_member(mobile=NEW_MOBILE)
        self.entry(member)
        response = self.client.get(self.URL)
        self.assertContains(response, f'bisher {MOBILE}, neu {NEW_MOBILE}')
        self.assertContains(response, 'Nummer im Chat geändert')
        self.assertNotContains(response, 'tellidepot-to-remove')

    def test_oeffnen_aendert_nichts(self):
        self.login()
        self.telli_member()
        with CaptureQueriesContext(connection) as context:
            self.client.get(self.URL)
        writes = [q['sql'] for q in context if re.match('INSERT|UPDATE|DELETE', q['sql']) and 'gartenberg_' in q['sql']]
        self.assertEqual(writes, [])

    def test_leeres_depot(self):
        self.login()
        self.assertContains(self.client.get(self.URL), 'hat keine Mitglieder')

    def test_nur_offene_austritte(self):
        self.login()
        member = self.telli_member()
        self.entry(member)
        self.leave(member)
        response = self.client.get(self.URL)
        self.assertContains(response, 'Aus Chat ausgetragen')
        self.assertNotContains(response, 'hat keine Mitglieder')

    def test_depot_umbenannt(self):
        self.login()
        member = self.telli_member()
        self.entry(member)
        Depot.objects.filter(pk=self.telli.pk).update(name='Telli')
        response = self.client.get(self.URL)
        self.assertContains(response, '«Aarau Telli»')
        self.assertNotContains(response, member.email)
        self.assertNotContains(response, '<button type="submit" name="action"')
        Depot.objects.filter(pk=self.telli.pk).update(name='Aarau Telli')
        self.assertEqual(self.status(member), Status.ADDED)

    def test_bestaetigen(self):
        self.login()
        member = self.telli_member()
        response = self.post('add', self.person(member))
        self.assertRedirects(response, self.URL)
        self.assertContains(response, 'Anna Muster: «Im Chat eingetragen» vermerkt.')
        self.assertEqual(self.status(member), Status.ADDED)

    def test_ueberholte_und_ungueltige_bestaetigungen(self):
        self.login()
        member = self.telli_member()
        person = self.person(member)
        for action, number in (('remove', MOBILE), ('add', NEW_MOBILE), ('gibtsnicht', MOBILE)):
            with self.subTest(action=action):
                response = self.post(action, person, number)
                self.assertRedirects(response, self.URL)
                self.assertContains(response, 'Nicht übernommen')
        self.assertEqual(self.status(member), Status.TO_ADD)

    def test_bestaetigung_nur_per_post(self):
        self.login()
        self.assertEqual(self.client.get(self.CONFIRM_URL).status_code, 405)


class AccessTest(PageTestBase):
    def menu(self):
        """Einträge im Menü «Depots» der Startseite; das Menü steht zweimal im HTML."""
        content = self.client.get('/').content.decode()
        menus = re.findall(r'id="depotman">(.*?)</ul>', content, re.S)
        self.assertIn(len(menus), (0, 2))
        return re.findall(r'<a class="nav-link[^>]*>\s*(.*?)\s*</a>', menus[0], re.S) if menus else None

    def coordinate(self, user):
        DepotCoordinator.objects.create(depot=self.frick, member=user.member)

    def test_mit_berechtigung(self):
        self.login()
        self.assertEqual(self.menu(), ['Tellidepot'])
        self.assertContains(self.client.get(self.URL), '<div class="collapse show" id="depotman">')

    def test_superuser_ohne_zuweisung(self):
        self.login(permission=False, superuser=True)
        self.assertEqual(self.menu(), ['Tellidepot'])
        self.assertEqual(self.client.get(self.URL).status_code, 200)

    def test_ohne_berechtigung(self):
        self.login(permission=False)
        member = self.telli_member()
        self.assertIsNone(self.menu())
        self.assertEqual(self.client.get(self.URL).status_code, 403)
        self.assertEqual(self.post('add', self.person(member)).status_code, 403)
        self.assertFalse(TellidepotChatEntry.objects.exists())

    def test_nicht_angemeldet(self):
        for url in (self.URL, self.CONFIRM_URL):
            self.assertEqual(self.client.post(url).status_code, 302)
        self.assertIn('/accounts/login/', self.client.get(self.URL).url)

    def test_koordination_eines_anderen_depots(self):
        self.coordinate(self.login(permission=False))
        entry, = self.menu()
        self.assertIn('Frick', entry)
        self.assertEqual(self.client.get(self.URL).status_code, 403)

    def test_koordination_und_berechtigung(self):
        self.coordinate(self.login())
        depot, telli = self.menu()
        self.assertIn('Frick', depot)
        self.assertEqual(telli, 'Tellidepot')


class ReportTest(PageTestBase):
    def run_report(self):
        return run_job(registry.jobs['tellidepot-chat'], due_date=TODAY)

    def recipients(self):
        return sorted(address for message in mail.outbox for address in message.to)

    def test_registriert_ab_sechs_uhr(self):
        self.assertEqual(registry.jobs['tellidepot-chat'].hour, 6)

    def test_offene_mutationen(self):
        self.user()
        self.telli_member('Anna', last_name="O'Neill")
        gone = self.telli_member('Gerd')
        self.entry(gone)
        self.leave(gone)
        run = self.run_report()
        message, = mail.outbox
        self.assertEqual(message.to, ['karin@e2e-test.local'])
        self.assertIn(f"Einzutragen:\n- Anna O'Neill, {MOBILE}, anna@e2e-test.local", message.body)
        self.assertIn(f'Auszutragen:\n- Gerd Muster, {MOBILE}, gerd@e2e-test.local', message.body)
        self.assertNotIn('Nummer geändert', message.body)
        self.assertRegex(message.body, r'https?://\S+' + reverse('manage-depot-telli'))
        self.assertEqual((run.status, run.result),
                         (JobRun.SUCCEEDED, '1 Einzutragen, 1 Auszutragen. Mail an 1 Empfänger.'))

    def test_nummer_geaendert(self):
        self.user()
        self.entry(self.telli_member(mobile=NEW_MOBILE))
        self.run_report()
        self.assertIn(f'- Anna Muster, bisher {MOBILE}, neu {NEW_MOBILE}, anna@e2e-test.local', mail.outbox[0].body)

    def test_taeglich_bis_bestaetigt(self):
        self.user()
        member = self.telli_member()
        report_open_changes(mock.Mock())
        report_open_changes(mock.Mock())
        self.assertEqual(len(mail.outbox), 2)
        self.confirm(member, Action.ADD)
        report_open_changes(mock.Mock())
        self.assertEqual(len(mail.outbox), 2)

    def test_nichts_offen(self):
        self.user()
        self.entry(self.telli_member('Anna'))
        self.entry(self.telli_member('Beat'), no_whatsapp=True)
        run = self.run_report()
        self.assertEqual((run.status, run.result), (JobRun.SUCCEEDED, 'Keine offenen Mutationen.'))
        self.assertEqual(mail.outbox, [])

    def test_empfaenger(self):
        permission = Permission.objects.get(codename='manage_tellidepot')
        group = Group.objects.create(name='Tellidepot')
        group.permissions.add(permission)
        self.user('Anna')
        self.user('Beat', permission=False).groups.add(group)
        self.user('Carla').groups.add(group)
        self.user('Doris', permission=False, superuser=True)
        self.user('Emil', superuser=True)
        inactive = self.user('Fritz')
        Member.objects.filter(user=inactive).update(cancellation_date=TODAY, deactivation_date=TODAY)
        User.objects.filter(pk=self.user('Gina').pk).update(is_active=False)
        self.telli_member('Neu')
        run = self.run_report()
        self.assertEqual(self.recipients(), [f'{name}@e2e-test.local' for name in ('anna', 'beat', 'carla', 'emil')])
        self.assertTrue(all(len(message.to) == 1 for message in mail.outbox))
        self.assertIn('4 Empfänger', run.result)

    def test_niemand_zugewiesen(self):
        self.telli_member()
        run = self.run_report()
        self.assertEqual(run.status, JobRun.SUCCEEDED)
        self.assertIn('niemandem zugewiesen', run.result)
        self.assertEqual(mail.outbox, [])

    def test_fehlendes_depot(self):
        self.user()
        self.entry(self.telli_member())
        Depot.objects.filter(pk=self.telli.pk).update(name='Telli')
        with self.assertLogs('gartenberg.jobs.runner', 'ERROR'):
            run = self.run_report()
        self.assertEqual(run.status, JobRun.FAILED)
        self.assertEqual(self.recipients(), ['info@e2e-test.local'])
        self.assertIn('«Aarau Telli»', mail.outbox[0].body)

    def test_ablauf(self):
        anna = self.user().member
        new, changed, gone = self.telli_member('Neu'), self.telli_member('Beat', mobile=NEW_MOBILE), self.telli_member('Gerd')
        for member in (changed, gone):
            self.entry(member)
        self.leave(gone)
        log = self.run_report().log
        self.assertEqual([line[9:] for line in log.splitlines()], [
            f'Einzutragen: Mitglied {new.pk}', f'Nummer geändert: Mitglied {changed.pk}',
            f'Auszutragen: Mitglied {gone.pk}', f'Mail an Mitglied {anna.pk}'])

    def test_ablauf_ohne_personendaten_bei_geloeschtem_mitglied(self):
        self.user()
        gone = self.telli_member('Gerd')
        entry = self.entry(gone)
        SubscriptionMembership.objects.filter(member=gone).delete()
        gone.delete()
        run = self.run_report()
        self.assertIn(f'Auszutragen: Chat-Eintrag {entry.pk}', run.log)
        for text in ('Gerd', 'Muster', '@', MOBILE):
            self.assertNotIn(text, run.log + run.result)

    def test_ablauf_ohne_empfaenger(self):
        member = self.telli_member()
        log = self.run_report().log
        self.assertIn(f'Einzutragen: Mitglied {member.pk}', log)
        self.assertIn('Empfänger fehlen', log)
