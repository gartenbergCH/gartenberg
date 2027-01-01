"""Stand der Schritte und Abgleich mit den Betriebsdaten (openspec: processes)."""
import datetime

from django.contrib.auth.models import Permission, User
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from juntagrico.entity.member import Member

from gartenberg.models import Process, ProcessMail, ProcessStep
from gartenberg.processes import registry
from gartenberg.processes.definition import Condition, Outcome, StepMail, no_due, outcome_is
from gartenberg.processes.engine import NotAssessable, build_context, reconcile
from gartenberg.tests.processes_base import ProcessMixin, at, moment, noted, step
from gartenberg.tests.test_assignment_amount import STORAGES, make_member

DONE, OPEN, WAITING, NOT_APPLICABLE = 'done', 'open', 'waiting', 'not_applicable'
DECISION = step('entscheid', outcomes=(Outcome('ja', 'Verlängern'), Outcome('nein', 'Nicht verlängern')))


def day(day, month=5):
    return datetime.date(2026, month, day)


class EngineTestBase(ProcessMixin, TestCase):
    def due(self, key):
        return self.states()[key].due


@override_settings(STORAGES=STORAGES)
class ModelTest(EngineTestBase):
    def test_ein_prozess_je_schluessel(self):
        self.start(step('a'))
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.start()
        self.start(key='2')
        self.assertEqual(Process.objects.count(), 2)

    def test_mitglied_in_der_datenverwaltung_loeschen(self):
        """Der Prozess verlangt dafür kein zusätzliches Recht und behält den Namen."""
        self.start(step('a'))
        self.done('a', completed_by=self.member.user, completed_by_name='Mia Test')
        staff = make_member('Dora', 'dora@e2e-test.local').user
        staff.user_permissions.set(
            Permission.objects.filter(codename__in=['view_member', 'delete_member', 'delete_user']))
        User.objects.filter(pk=staff.pk).update(is_staff=True)
        self.client.force_login(User.objects.get(pk=staff.pk))
        self.client.post(reverse('admin:juntagrico_member_delete', args=[self.member.pk]), {'post': 'yes'})
        self.assertFalse(Member.objects.filter(pk=self.member.pk).exists())
        self.process.refresh_from_db()
        self.assertEqual((self.process.member, self.process.member_name), (None, 'Mia Test'))
        self.assertEqual(self.record('a').completed_by_name, 'Mia Test')


class ReleaseTest(EngineTestBase):
    """Freigabe der Schritte"""
    def test_zwei_voraussetzungen(self):
        self.start(step('a'), step('b'), step('c', 'a', 'b'))
        self.assertStates(a=OPEN, b=OPEN, c=WAITING)
        self.done('a')
        self.assertStates(a=DONE, b=OPEN, c=WAITING)
        self.done('b')
        self.assertStates(a=DONE, b=DONE, c=OPEN)

    def test_zeitpunkt(self):
        """Spätester Abschluss der Voraussetzungen, auch über nicht zutreffende hinweg, sonst der Beginn."""
        self.start(
            step('a'), step('b'), step('c', 'a', 'b'),
            step('d', 'a', condition=Condition('Nie', lambda context: False)), step('e', 'd'), started_at=moment(1))
        self.assertEqual(self.states()['a'].released_at, moment(1))
        self.done('a', moment(5))
        self.done('b', moment(3))
        self.assertEqual(self.states()['c'].released_at, moment(5))
        self.assertEqual(self.states()['e'].released_at, moment(5))


class ConditionTest(EngineTestBase):
    """Bedingte Schritte"""
    def start_decision(self):
        self.start(
            DECISION, step('umwandeln', 'entscheid', condition=outcome_is('entscheid', 'ja')),
            step('beenden', 'entscheid', condition=outcome_is('entscheid', 'nein')),
            step('ablegen', 'umwandeln', 'beenden'))

    def test_entscheid(self):
        self.start_decision()
        self.assertStates(entscheid=OPEN, umwandeln=WAITING, beenden=WAITING, ablegen=WAITING)
        self.done('entscheid', outcome='ja')
        self.assertStates(entscheid=DONE, umwandeln=OPEN, beenden=NOT_APPLICABLE, ablegen=WAITING)
        self.done('umwandeln')
        self.assertStates(entscheid=DONE, umwandeln=DONE, beenden=NOT_APPLICABLE, ablegen=OPEN)

    def test_bedingung_aendert_sich(self):
        self.start(step('a'), step('b', condition=Condition('Ausgeliehen', noted('ausgeliehen'))))
        self.assertStates(a=OPEN, b=NOT_APPLICABLE)
        self.note('ausgeliehen')
        self.assertStates(a=OPEN, b=OPEN)

    def test_bedingung_liest_angaben_eines_offenen_schritts(self):
        self.start(step('a'), step('b', condition=Condition(
            'Mit Nachholen', lambda context: context.data('a').get('nachholen', False))))
        ProcessStep.objects.create(process=self.process, key='a', label='A', data={'nachholen': True})
        self.assertStates(a=OPEN, b=OPEN)

    def test_erledigter_schritt_bleibt_erledigt(self):
        self.start(step('a', condition=Condition('Ausgeliehen', noted('ausgeliehen'))), step('b'))
        self.done('a')
        self.assertStates(a=DONE, b=OPEN)


class DueTest(EngineTestBase):
    """Fälligkeit, Eigene Frist"""
    def test_ohne_eigene_regel(self):
        self.start(step('a'), step('b', 'a'), started_at=moment(3))
        self.assertEqual(self.due('a'), day(10))
        self.assertIsNone(self.due('b'))
        self.done('a', moment(8))
        self.assertEqual(self.due('b'), day(15))
        self.assertIsNone(self.due('a'))

    def test_freigabe_kurz_nach_mitternacht(self):
        self.start(step('a'), started_at=moment(3, hour=0, minute=30))  # in UTC noch der Vortag
        self.assertEqual(self.due('a'), day(10))

    def test_ueberfaellig_ab_dem_tag_in_schweizer_zeit(self):
        self.start(step('a'), started_at=moment(3))
        for now, overdue in ((at(9, hour=23, minute=59), False), (at(10, hour=0, minute=1), True), (at(11), True)):
            with now:
                self.assertIs(self.states()['a'].overdue, overdue)

    def test_regel_folgt_den_betriebsdaten(self):
        self.start(step('a', due=lambda context: datetime.date.fromisoformat(context.subject.notes)))
        for date in (day(16), day(16, month=6)):
            self.note(date.isoformat())
            self.assertEqual(self.due('a'), date)

    def test_regel_folgt_der_letzten_mail(self):
        def two_weeks_after_last_mail(context):
            mails = context.mails('mahnen')
            return mails[-1].sent_at.date() + datetime.timedelta(days=14) if mails else context.today
        self.start(step('mahnen', mail=StepMail('m', 'Mahnung', completes=False), due=two_weeks_after_last_mail))
        with at(20):
            self.assertEqual(self.due('mahnen'), day(20))
        for sent_at in (moment(1, month=6), moment(21)):
            ProcessMail.objects.create(process=self.process, step_key='mahnen', sent_at=sent_at, subject='Mahnung')
        self.assertEqual(self.due('mahnen'), day(15, month=6))

    def test_ohne_faelligkeit(self):
        self.start(step('a', due=no_due), started_at=moment(3))
        self.assertIsNone(self.due('a'))
        self.assertIs(self.states()['a'].overdue, False)

    def test_wartender_schritt_ist_nicht_ueberfaellig(self):
        self.start(step('a'), step('b', 'a', due=lambda context: day(3)))
        state = self.states()['b']
        self.assertEqual((state.status, state.due, state.overdue), (WAITING, day(3), False))

    def test_eigene_frist_geht_vor(self):
        self.start(step('a', due=lambda context: day(3)), step('b', 'a'))
        for key in 'ab':
            ProcessStep.objects.create(process=self.process, key=key, label=key, custom_due=day(3, month=6))
            state = self.states()[key]
            self.assertEqual((state.due, state.has_custom_due), (day(3, month=6), True))


class ChangedDefinitionTest(EngineTestBase):
    """Geänderte Definition"""
    def test_laufender_prozess_folgt_dem_neuen_ablauf(self):
        self.start(step('a'), step('weg', 'a'), step('offen'))
        self.done('a')
        self.done('weg')
        self.define(step('a'), step('neu', 'a'))
        self.assertStates(a=DONE, neu=OPEN)
        self.assertFalse(reconcile(self.process))
        self.assertTrue(self.process.steps.filter(key='weg').exists())

    def test_entfernter_letzter_schritt(self):
        self.start(step('a'), step('b'))
        self.done('a')
        self.define(step('a'))
        self.assertTrue(reconcile(self.process))
        self.assertStatus(Process.COMPLETED)

    def test_beendeter_prozess_bleibt_beendet(self):
        self.start(step('a'))
        self.done('a')
        reconcile(self.process)
        self.define(step('a'), step('neu'))
        self.assertFalse(reconcile(self.process))
        self.assertStatus(Process.COMPLETED)


class ReconcileTest(EngineTestBase):
    """Automatische Erkennung, Abschluss und Abbruch"""
    def test_abo_aktiviert(self):
        self.start(step('aktivieren', detect=noted('aktiv')), step('b', 'aktivieren'))
        self.assertFalse(reconcile(self.process))
        self.note('aktiv')
        with at(5):
            self.assertTrue(reconcile(self.process))
        record = self.record('aktivieren')
        self.assertEqual((record.source, record.completed_at, record.completed_by, record.label),
                         (ProcessStep.AUTO, moment(5), None, 'Aktivieren'))
        self.assertStates(aktivieren=DONE, b=OPEN)

    def test_mehrere_auf_einmal(self):
        self.start(step('a', detect=noted('aktiv')), step('b', 'a', detect=noted('aktiv')), step('c', 'b'))
        self.note('aktiv')
        reconcile(self.process)
        self.assertStates(a=DONE, b=DONE, c=OPEN)

    def test_wartender_schritt_wird_nicht_beurteilt(self):
        self.start(step('a'), step('b', 'a', detect=noted('aktiv')))
        self.note('aktiv')
        self.assertFalse(reconcile(self.process))
        self.assertStates(a=OPEN, b=WAITING)

    def test_von_hand_erledigt_bleibt(self):
        self.start(step('a', detect=noted('aktiv')), step('b'))
        self.done('a', moment(3), completed_by_name='Anna Test')
        self.note('aktiv')
        self.assertFalse(reconcile(self.process))
        record = self.record('a')
        self.assertEqual((record.source, record.completed_at, record.completed_by_name),
                         (ProcessStep.MANUAL, moment(3), 'Anna Test'))

    def test_erkannter_schritt_behaelt_seine_angaben(self):
        self.start(step('a', detect=noted('aktiv')), step('b'))
        ProcessStep.objects.create(process=self.process, key='a', label='A', note='Angerufen', data={'zahl': 3})
        self.note('aktiv')
        reconcile(self.process)
        record = self.record('a')
        self.assertEqual((record.note, record.data, record.source), ('Angerufen', {'zahl': 3}, ProcessStep.AUTO))

    def test_abschluss(self):
        self.start(step('a', detect=noted('aktiv')), step('b', condition=Condition('Nie', lambda context: False)))
        self.note('aktiv')
        with at(5):
            reconcile(self.process)
        # `process` selbst ist aktuell
        self.assertEqual((self.process.status, self.process.ended_at, self.process.end_reason),
                         (Process.COMPLETED, moment(5), ''))
        self.assertFalse(self.process.abort_report_pending)

    def test_wartender_schritt_verhindert_den_abschluss(self):
        self.start(step('a'), step('b', 'a'))
        self.done('b')
        self.assertFalse(reconcile(self.process))

    def test_anlass_weggefallen(self):
        self.start(step('a', detect=noted('zurückgezogen')))
        self.note('zurückgezogen')
        with at(5):
            self.assertTrue(reconcile(self.process))
        self.assertEqual((self.process.status, self.process.ended_at, self.process.end_reason),
                         (Process.ABORTED, moment(5), 'Kündigung zurückgezogen'))
        self.assertTrue(self.process.abort_report_pending)
        self.assertFalse(self.process.steps.exists())

    def test_ohne_aenderung_wird_nichts_geschrieben(self):
        self.start(step('a', detect=noted('aktiv')), step('b', 'a'))
        with CaptureQueriesContext(connection) as queries:
            self.assertFalse(reconcile(self.process))
        self.assertTrue(queries.captured_queries)
        for query in queries.captured_queries:
            self.assertTrue(query['sql'].startswith('SELECT'), query['sql'])
            self.assertNotIn('FOR UPDATE', query['sql'])

    def test_inzwischen_beendet(self):
        """Ein gleichzeitiger Abgleich war schneller."""
        self.start(step('a', detect=noted('aktiv')))
        self.note('aktiv')
        stale = Process.objects.get(pk=self.process.pk)
        Process.objects.update(status=Process.ABORTED, ended_at=moment(3), end_reason='Irrtum')
        self.assertFalse(reconcile(stale))
        self.assertEqual((stale.status, stale.end_reason), (Process.ABORTED, 'Irrtum'))
        self.assertFalse(stale.steps.exists())


class NotAssessableTest(EngineTestBase):
    """Nicht auffindbarer Gegenstand"""
    def assertNotAssessable(self):
        before = Process.objects.filter(pk=self.process.pk).values().get()
        process = Process.objects.get(pk=self.process.pk)
        with self.assertRaises(NotAssessable):
            build_context(process)
        with self.assertRaises(NotAssessable):
            reconcile(process)
        self.assertEqual(Process.objects.filter(pk=self.process.pk).values().get(), before)

    def test_gegenstand_geloescht(self):
        self.start(step('a', detect=lambda context: True))
        Process.objects.update(subject_id=0)
        self.assertNotAssessable()

    def test_mitglied_geloescht(self):
        self.start(step('a', detect=lambda context: True))
        Process.objects.update(subject_id=make_member('Otto', 'otto@e2e-test.local').pk)  # der Gegenstand besteht noch
        self.member.delete()
        self.assertNotAssessable()

    def test_prozessart_entfernt(self):
        self.start(step('a'))
        registry.process_types.clear()
        self.assertNotAssessable()
