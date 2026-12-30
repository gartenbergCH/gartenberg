"""Verfrühte Arbeitseinsätze (openspec: early-assignments)."""
import datetime
import re
from unittest import mock

from django.contrib.auth.models import Group, Permission, User
from django.core import mail
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from juntagrico.entity.depot import Depot
from juntagrico.entity.jobs import ActivityArea, Assignment, JobType, OneTimeJob, RecuringJob
from juntagrico.entity.location import Location
from juntagrico.entity.member import Member, SubscriptionMembership
from juntagrico.entity.subs import Subscription, SubscriptionPart
from juntagrico.entity.subtypes import SubscriptionBundle, SubscriptionCategory, SubscriptionType

from gartenberg.early_assignments import NoLongerEarly, confirm_entry, early_assignments
from gartenberg.jobs import registry
from gartenberg.jobs.runner import run_job
from gartenberg.models import EarlyAssignmentEntry, JobRun
from gartenberg.tests.test_assignment_amount import STORAGES, make_member

URL = '/manage/assignments/early'
APRIL = datetime.date(2025, 4, 1)


def day(month, day=10, year=2025):
    return datetime.date(year, month, day)


@override_settings(STORAGES=STORAGES)
class EarlyTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.location = Location.objects.create(name='Hof')
        cls.area = ActivityArea.objects.create(name='Anbau')
        cls.job_type = JobType.objects.create(
            name='Jäten', activityarea=cls.area, default_duration=2, location=cls.location)
        cls.depot = Depot.objects.create(name='Hofdepot', weekday=2, location=cls.location)
        bundle = SubscriptionBundle.objects.create(
            long_name='Gemüse', category=SubscriptionCategory.objects.create(name='Gemüse'))
        cls.half = SubscriptionType.objects.create(name='Halb', bundle=bundle, required_assignments=4, price=100)
        cls.anna = cls.member('Anna')

    @staticmethod
    def member(first_name):
        return make_member(first_name, f'{first_name.lower()}@e2e-test.local')

    def user(self, first_name, *codenames, **fields):
        user = self.member(first_name).user
        user.user_permissions.set(Permission.objects.filter(codename__in=codenames))
        User.objects.filter(pk=user.pk).update(**fields)
        return User.objects.get(pk=user.pk)

    def join(self, member, start, end=None):
        """Abo mit Mitgliedschaft vom ersten bis und mit letztem Tag; `start=None` für einen ausstehenden Beitritt."""
        dates = {'activation_date': start, 'cancellation_date': end, 'deactivation_date': end}
        subscription = Subscription.objects.create(depot=self.depot, start_date=start or day(1), end_date=end, **dates)
        SubscriptionPart.objects.create(subscription=subscription, type=self.half, **dates)
        SubscriptionMembership.objects.create(member=member, subscription=subscription, join_date=start, leave_date=end)
        return subscription

    def assignment(self, date, member=None, amount=1, time=datetime.time(9), **job):
        when = timezone.make_aware(datetime.datetime.combine(date, time))
        job = RecuringJob.objects.create(type=self.job_type, slots=4, time=when, **job)
        return Assignment.objects.create(job=job, member=member or self.anna, amount=amount)

    def early(self, date=None, **kwargs):
        """Offener verfrühter Einsatz von Anna, deren Abo im April 2025 beginnt."""
        if not self.anna.subscriptionmembership_set.exists():
            self.join(self.anna, APRIL)
        return self.assignment(date or day(3), **kwargs)

    def assertEarly(self, *assignments):
        self.assertCountEqual(early_assignments(), assignments)


class RuleTest(EarlyTestBase):
    """Verfrühter Arbeitseinsatz, Abobeginn"""
    def test_vor_dem_ersten_abo(self):
        self.join(self.anna, APRIL)
        self.assertEarly(self.assignment(day(3)))

    def test_fruehere_jahre(self):
        self.join(self.anna, APRIL)
        self.assertEarly(self.assignment(day(3, year=2019)))

    def test_luecke_zwischen_zwei_abos(self):
        self.join(self.anna, day(1, 1, 2024), day(12, 31, 2024))
        self.join(self.anna, APRIL)
        self.assignment(day(6, year=2024))
        self.assertEarly(self.assignment(day(2)))

    def test_randtage_gegenueber_juntagrico(self):
        """Ein Einsatz ist nie zugleich angerechnet und verfrüht, und an den Randtagen immer angerechnet."""
        first = self.join(self.anna, day(1), day(2))
        second = self.join(self.anna, day(4))
        for date, credited in ((day(1, 9), False), (day(1), True), (day(2), True), (day(2, 11), False),
                               (day(4, 9), False), (day(4), True)):
            with self.subTest(date=date):
                assignment = self.assignment(date)
                counts = Subscription.objects.filter(pk__in=(first.pk, second.pk)).annotate_assignment_counts(date, date)
                self.assertEqual(sum(sub.assignment_count for sub in counts), int(credited))
                self.assertEarly(*([] if credited else [assignment]))
                assignment.delete()

    def test_ohne_spaeteres_abo(self):
        self.assignment(day(3))
        self.join(self.anna, day(1, 1, 2024), day(12, 31, 2024))
        self.assertEarly()

    def test_ausstehender_beitritt(self):
        self.join(self.anna, None)
        self.assignment(day(3))
        self.assertEarly()

    def test_abo_einer_anderen_person(self):
        self.join(self.member('Beat'), APRIL)
        self.assignment(day(3))
        self.assertEarly()

    def test_kuenftig_oder_abgesagt(self):
        today = timezone.localdate()
        self.join(self.anna, APRIL)
        SubscriptionMembership.objects.update(join_date=today + datetime.timedelta(days=90))
        self.assignment(today + datetime.timedelta(days=7))
        self.assignment(today - datetime.timedelta(days=7), canceled=True)
        self.assertEarly(self.assignment(today - datetime.timedelta(days=7)))

    def test_kurz_nach_mitternacht_gilt_die_schweizer_zeit(self):
        self.join(self.anna, day(7, 1))
        self.assignment(day(7, 1), time=datetime.time(0, 30))
        self.assertEarly(self.assignment(day(6, 30), time=datetime.time(23, 30)))

    def test_abobeginn_ist_der_frueheste_beitritt_danach(self):
        self.join(self.anna, APRIL, day(8, 31))
        self.join(self.anna, day(1, 1, 2026))
        self.assignment(day(3))
        self.assertEqual(early_assignments().get().subscription_start, APRIL)

    def test_bezeichnung_wie_juntagrico(self):
        self.early()
        types = [JobType.objects.create(name=name, displayed_name=displayed, activityarea=self.area, default_duration=2,
                                        location=self.location) for name, displayed in (('a', ''), ('b', 'Ernten'))]
        when = timezone.make_aware(datetime.datetime(2025, 3, 5, 9))
        jobs = [RecuringJob.objects.create(type=job_type, slots=1, time=when) for job_type in types]
        jobs += [OneTimeJob.objects.create(name=name, displayed_name=displayed, activityarea=self.area, slots=1, time=when,
                                           location=self.location, default_duration=2)
                 for name, displayed in (('c', ''), ('d', 'Hoffest'))]
        for job in jobs:
            assignment = Assignment.objects.create(job=job, member=self.anna, amount=1)
            with self.subTest(job.type.name):
                self.assertEqual(early_assignments().get(pk=assignment.pk).title, job.type.get_name)


class ConfirmTest(EarlyTestBase):
    """Nachtrag bestätigen, Überholte Bestätigung, Berechtigung zum Bestätigen"""
    def setUp(self):
        self.carla = self.user('Carla', 'change_assignment')

    def confirm(self, assignment_id, user=None):
        self.client.force_login(user or self.carla)
        return self.client.post(f'{URL}/{assignment_id}/confirm', follow=True)

    def test_bestaetigen(self):
        assignment = self.early()
        now = timezone.make_aware(datetime.datetime(2026, 12, 30, 14, 5))
        with mock.patch('gartenberg.early_assignments.timezone.now', return_value=now):
            response = self.confirm(assignment.pk)
        self.assertRedirects(response, URL)
        self.assertContains(response, 'Der Nachtrag ist vermerkt.')
        self.assertContains(response, '30.12.2026 14:05 durch Carla Test')
        self.assertNotContains(response, 'Nachtrag bestätigen</button>')
        self.assertEqual(EarlyAssignmentEntry.objects.get().confirmed_by, self.carla)

    def test_weiterer_einsatz_derselben_person_ist_offen(self):
        self.confirm(self.early().pk)
        other = self.early(day(2))
        self.assertEqual(early_assignments().get(is_open=True), other)

    def test_bereits_bestaetigt(self):
        assignment = self.early()
        self.confirm(assignment.pk)
        before = EarlyAssignmentEntry.objects.values().get()
        response = self.confirm(assignment.pk, self.user('Dora', 'change_assignment'))
        self.assertContains(response, 'bereits als nachgetragen vermerkt')
        self.assertEqual(EarlyAssignmentEntry.objects.values().get(), before)

    def test_gleichzeitig_bestaetigt(self):
        """Der andere Vermerk entsteht zwischen Prüfung und Anlegen."""
        assignment = self.early()

        def other_first():
            EarlyAssignmentEntry.objects.create(
                assignment=assignment, confirmed_at=timezone.now(), confirmed_by_name='Dora')
            return early_assignments()
        with mock.patch('gartenberg.early_assignments.early_assignments', side_effect=other_first):
            self.assertFalse(confirm_entry(assignment.pk, self.carla))
        self.assertEqual(EarlyAssignmentEntry.objects.get().confirmed_by_name, 'Dora')

    def test_nicht_mehr_verfrueht(self):
        assignment = self.early()
        SubscriptionMembership.objects.update(join_date=day(3, 9))
        self.assertContains(self.confirm(assignment.pk), 'gilt nicht mehr als verfrüht')
        self.assertFalse(EarlyAssignmentEntry.objects.exists())

    def test_geloeschter_einsatz(self):
        with self.assertRaises(NoLongerEarly):
            confirm_entry(999999, self.carla)
        self.assertContains(self.confirm(999999), 'gilt nicht mehr als verfrüht')

    def test_konto_ohne_mitglied(self):
        root = User.objects.create_superuser('root', 'root@e2e-test.local', 'x')
        self.assertTrue(confirm_entry(self.early().pk, root))
        entry = EarlyAssignmentEntry.objects.get()
        self.assertEqual(entry.confirmed_by_name, 'root')
        root.delete()
        entry.refresh_from_db()
        self.assertEqual((entry.confirmed_by, entry.confirmed_by_name), (None, 'root'))

    def test_nur_leserecht(self):
        assignment = self.early()
        lea = self.user('Lea', 'view_assignment')
        self.assertEqual(self.confirm(assignment.pk, lea).status_code, 403)
        self.assertFalse(EarlyAssignmentEntry.objects.exists())
        response = self.client.get(URL)
        self.assertContains(response, 'Offen')
        self.assertNotContains(response, 'Nachtrag bestätigen</button>')

    def test_nur_per_post(self):
        assignment = self.early()
        self.client.force_login(self.carla)
        self.assertEqual(self.client.get(f'{URL}/{assignment.pk}/confirm').status_code, 405)

    def test_bestaetigten_einsatz_in_der_datenverwaltung_loeschen(self):
        assignment = self.early()
        self.confirm(assignment.pk)
        # Vergangene Einsätze gibt juntagrico nur mit einem eigenen Recht frei
        self.client.force_login(
            self.user('Dora', 'view_assignment', 'delete_assignment', 'can_edit_past_jobs', is_staff=True))
        self.client.post(reverse('admin:juntagrico_assignment_delete', args=[assignment.pk]), {'post': 'yes'})
        self.assertFalse(Assignment.objects.exists())
        self.assertFalse(EarlyAssignmentEntry.objects.exists())


class PageTest(EarlyTestBase):
    """Menüpunkt und Zugriff, Übersicht, Reihenfolge"""
    def open(self, user=None):
        self.client.force_login(user or self.user('Lea', 'view_assignment'))
        return self.client.get(URL)

    def rows(self, response):
        return [int(pk) for pk in re.findall(r'data-assignment-id="(\d+)"', response.content.decode())]

    def test_zeile(self):
        assignment = self.early(amount=1.5)
        response = self.open()
        for text in ('Anna', 'Test', 'anna@e2e-test.local', '10.03.2025', 'Jäten', '1,5', '01.04.2025', 'Offen',
                     f'/admin/juntagrico/assignment/{assignment.pk}/change/', 'innerhalb der Laufzeit des Abos nachtragen'):
            self.assertContains(response, text)

    def test_reihenfolge(self):
        february, march, entered = self.early(day(2, 1)), self.early(day(3, 1)), self.early(day(3, 20))
        confirm_entry(entered.pk, self.user('Carla'))
        response = self.open()
        self.assertEqual(self.rows(response), [march.pk, february.pk, entered.pk])
        self.assertEqual(re.findall(r'data-status="(\w+)"', response.content.decode()), ['open', 'open', 'entered'])

    def test_keine(self):
        response = self.open()
        self.assertContains(response, 'Es gibt keine verfrühten Arbeitseinsätze.')
        self.assertNotContains(response, '<table')

    def test_verschobener_einsatz_verschwindet(self):
        assignment = self.early()
        assignment.job = self.assignment(day(5)).job
        assignment.save()
        self.assertEqual(self.rows(self.open()), [])

    def test_bestaetigter_nicht_mehr_verfruehter_verschwindet(self):
        confirm_entry(self.early().pk, self.user('Carla'))
        SubscriptionMembership.objects.update(join_date=day(3, 9))
        self.assertEqual(self.rows(self.open()), [])

    def test_zugriff_und_menue(self):
        for name, codenames, fields, allowed in (
                ('Lea', ['view_assignment'], {}, True), ('Carla', ['change_assignment'], {}, True),
                ('Sam', [], {'is_superuser': True}, True), ('Tom', ['receive_early_assignments'], {}, False)):
            with self.subTest(name):
                self.assertEqual(self.open(self.user(name, *codenames, **fields)).status_code, 200 if allowed else 403)
                home = self.client.get('/', follow=True).content.decode()
                self.assertEqual('menu-early-assignments' in home, allowed)

    def test_untermenue_aufgeklappt(self):
        self.assertContains(self.open(), 'class="collapse show" id="assman"')

    def test_nicht_angemeldet(self):
        self.assertRedirects(self.client.get(URL), f'/accounts/login/?next={URL}')

    def test_anzahl_abfragen_unabhaengig_von_den_zeilen(self):
        lea = self.user('Lea', 'view_assignment')
        self.open(lea)  # füllt Caches, die nichts mit den Zeilen zu tun haben
        counts = []
        for number in (2, 8):
            for index in range(number):
                member = self.member(f'P{number}x{index}')
                self.join(member, APRIL)
                assignment = self.assignment(day(3), member)
                if index % 2:
                    confirm_entry(assignment.pk, lea)
            with CaptureQueriesContext(connection) as context:
                self.open(lea)
            counts.append(len(context))
        self.assertEqual(len(self.rows(self.open(lea))), 10)
        self.assertEqual(*counts)


class ReportTest(EarlyTestBase):
    """Tägliche Meldung, Empfänger, Protokoll"""
    PERMISSION = 'receive_early_assignments'

    def run_report(self):
        run = run_job(registry.jobs['early-assignments'])
        for text in ('Anna', 'Test', '@'):
            self.assertNotIn(text, run.log + run.result)
        return run

    def test_registriert_ab_sechs_uhr(self):
        self.assertEqual(registry.jobs['early-assignments'].hour, 6)

    def test_inhalt(self):
        self.user('Rita', self.PERMISSION)
        Member.objects.filter(pk=self.anna.pk).update(last_name="O'Neill")
        newer, older = self.early(amount=1.5), self.early(day(2))
        run = self.run_report()
        message, = mail.outbox
        self.assertEqual(message.to, ['rita@e2e-test.local'])
        self.assertIn('Verfrühte Arbeitseinsätze nachtragen (2)', message.subject)
        self.assertIn('Diese 2 Arbeitseinsätze wurden', message.body)
        self.assertIn("- Anna O'Neill, 10.03.2025: Jäten\n  Wert 1,50, Abobeginn 01.04.2025\n", message.body)
        links = re.findall(r'https?://\S+/admin/juntagrico/assignment/(\d+)/change/', message.body)
        self.assertEqual(links, [str(older.pk), str(newer.pk)])
        self.assertRegex(message.body, rf'https?://\S+{URL}\n')
        self.assertEqual(run.status, JobRun.SUCCEEDED)

    def test_taeglich_bis_bestaetigt(self):
        rita = self.user('Rita', self.PERMISSION)
        assignment = self.early()
        self.run_report()
        self.run_report()
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn('Dieser Arbeitseinsatz wurde', mail.outbox[0].body)
        confirm_entry(assignment.pk, rita)
        run = self.run_report()
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual((run.status, run.result), (JobRun.SUCCEEDED, 'Keine offenen verfrühten Einsätze.'))

    def test_empfaenger(self):
        group = Group.objects.create(name='Einsätze')
        group.permissions.add(Permission.objects.get(codename=self.PERMISSION))
        self.user('Rita', self.PERMISSION)
        self.user('Beat').groups.add(group)
        self.user('Sam', is_superuser=True)
        self.user('Emil', self.PERMISSION, is_superuser=True)
        self.user('Lea', 'view_assignment', 'change_assignment')
        self.user('Gina', self.PERMISSION, is_active=False)
        Member.objects.filter(user=self.user('Fritz', self.PERMISSION)).update(
            cancellation_date=APRIL, deactivation_date=APRIL)
        self.early()
        self.run_report()
        self.assertEqual(sorted(message.to for message in mail.outbox),
                         [[f'{name}@e2e-test.local'] for name in ('beat', 'emil', 'rita')])

    def test_niemand_zugewiesen(self):
        self.user('Sam', is_superuser=True)
        self.early()
        run = self.run_report()
        self.assertEqual(run.status, JobRun.SUCCEEDED)
        self.assertIn('«Meldung verfrühter Arbeitseinsätze erhalten» ist niemandem zugewiesen', run.result)
        self.assertIn('Empfänger fehlen', run.log)
        self.assertEqual(mail.outbox, [])

    def test_protokoll(self):
        for name in ('Rita', 'Beat', 'Dora'):
            self.user(name, self.PERMISSION)
        assignments = [self.early(day(2)), self.early()]
        run = self.run_report()
        self.assertEqual(run.result, 'Offene verfrühte Einsätze: 2. Mail an 3 Empfänger.')
        self.assertEqual([line[9:] for line in run.log.splitlines()][:2],
                         [f'Offen: Einsatz {a.pk}, Mitglied {self.anna.pk}' for a in assignments])

    def test_versand_schlaegt_fehl(self):
        self.user('Rita', self.PERMISSION)
        self.early()
        with (mock.patch('gartenberg.jobs.recipients.EmailBuilder.send', side_effect=OSError('rita@e2e-test.local')),
              self.assertLogs('gartenberg.jobs.runner', 'ERROR')):
            run = self.run_report()
        self.assertEqual((run.status, run.result), (JobRun.FAILED, 'Mail nicht versendet (OSError).'))
