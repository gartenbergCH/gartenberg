"""Handlungen an einem Prozess und Zugriff darauf (openspec: processes)."""
import datetime
import threading
import time

from django import forms
from django.contrib.auth.models import AnonymousUser, Group, Permission, User
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from juntagrico.entity.member import Member

from gartenberg.models import Process, ProcessMail, ProcessStep
from gartenberg.processes import engine
from gartenberg.processes.access import can_manage, managers, unassigned
from gartenberg.processes.definition import Condition, Outcome, outcome_is
from gartenberg.processes.engine import ActionRejected, StepNotOpen
from gartenberg.processes.forms import StepForm
from gartenberg.tests.processes_base import ProcessMixin, at, moment, noted, step
from gartenberg.tests.test_assignment_amount import make_member

DONE, OPEN, WAITING, NOT_APPLICABLE = 'done', 'open', 'waiting', 'not_applicable'


class MissingForm(StepForm):
    fehlende = forms.IntegerField(label='Fehlende Einsätze', min_value=0)
    bis = forms.DateField(required=False)

    def clean(self):
        if self.context.subject.notes == 'gesperrt':
            raise ValidationError('Das Mitglied ist gesperrt.')


class ActionTestBase(ProcessMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.anna = self.manager('Anna')

    def complete(self, key, **kwargs):
        engine.complete_step(self.process, key, self.anna, **kwargs)

    def assertInvalid(self, *fields, action, **kwargs):
        with self.assertRaises(ValidationError) as caught:
            action(**kwargs)
        self.assertEqual(set(caught.exception.message_dict), set(fields))


class CompleteTest(ActionTestBase):
    """Erledigen von Hand, Hindernis"""
    def test_mit_notiz(self):
        self.start(step('a'), step('b', 'a'))
        with at(5):
            self.complete('a', note=' Angerufen ')
        record = self.record('a')
        self.assertEqual(
            (record.completed_at, record.completed_by, record.completed_by_name, record.source, record.note,
             record.label),
            (moment(5), self.anna, 'Anna Test', ProcessStep.MANUAL, 'Angerufen', 'A'))
        self.assertStates(a=DONE, b=OPEN)

    def test_nur_offene_schritte(self):
        self.start(step('a'), step('b', 'a'), step('c', condition=Condition('Nie', lambda context: False)))
        for key in ('b', 'c', 'fehlt'):
            with self.subTest(key=key), self.assertRaises(StepNotOpen):
                self.complete(key)
        self.assertFalse(ProcessStep.objects.exists())

    def test_ausgang_ist_noetig(self):
        self.start(step('a', outcomes=(Outcome('reduktion', 'Reduktion'), Outcome('erhoehung', 'Erhöhung'))),
                   step('b', 'a'))
        for outcome in ('', 'anderes'):
            self.assertInvalid('outcome', action=self.complete, key='a', outcome=outcome)
        self.assertStates(a=OPEN, b=WAITING)
        self.complete('a', outcome='reduktion')
        self.assertEqual(self.record('a').outcome, 'reduktion')

    def test_ausgang_ohne_auswahl(self):
        self.start(step('a'))
        self.assertInvalid('outcome', action=self.complete, key='a', outcome='ja')

    def test_ausnahme_eines_automatischen_schritts(self):
        self.start(step('a', manual=False, detect=noted('aktiv'),
                        outcomes=(Outcome('unmoeglich', 'Auszahlung nicht möglich', note_required=True),)))
        self.assertInvalid('note', action=self.complete, key='a', outcome='unmoeglich', note='  ')
        self.complete('a', outcome='unmoeglich', note='Konto fehlt')
        record = self.record('a')
        self.assertEqual((record.source, record.note), (ProcessStep.MANUAL, 'Konto fehlt'))

    def test_nur_automatisch(self):
        self.start(step('a', manual=False, detect=noted('aktiv')))
        with self.assertRaisesMessage(ActionRejected, 'nicht von Hand'):
            self.complete('a')
        self.assertStates(a=OPEN)

    def test_hindernis(self):
        self.start(step('a', obstacle=lambda context: None if context.subject.notes else 'Das Kündigungsdatum fehlt.'))
        with self.assertRaisesMessage(ActionRejected, 'Das Kündigungsdatum fehlt.'):
            self.complete('a')
        self.assertStates(a=OPEN)
        self.note('2026-05-03')
        self.complete('a')
        self.assertStatus(Process.COMPLETED)

    def test_letzter_schritt_schliesst_ab(self):
        self.start(step('a'), step('b'))
        self.complete('a')
        self.assertStatus(Process.RUNNING)
        self.complete('b')
        self.assertStatus(Process.COMPLETED)

    def test_danach_wird_abgeglichen(self):
        self.start(step('a'), step('b', 'a', detect=noted('aktiv')), step('c', 'b'))
        self.note('aktiv')
        self.complete('a')
        self.assertStates(a=DONE, b=DONE, c=OPEN)

    def test_ohne_gegenstand(self):
        self.start(step('a'))
        Process.objects.update(subject_id=0)
        with self.assertRaises(ActionRejected):
            self.complete('a')


class FormTest(ActionTestBase):
    """Angaben zu einem Schritt"""
    def setUp(self):
        super().setUp()
        self.start(step('a', form=MissingForm), step('b', condition=Condition(
            'Mit fehlenden Einsätzen', lambda context: context.data('a').get('fehlende', 0) > 0)))

    def save(self, **kwargs):
        engine.save_step(self.process, 'a', **kwargs)

    def test_ungueltige_zahl(self):
        for action in (self.save, lambda **kwargs: self.complete('a', **kwargs)):
            self.assertInvalid('fehlende', action=action, data={'fehlende': '-1'})
            self.assertInvalid('fehlende', action=action)
        self.assertFalse(ProcessStep.objects.exists())

    def test_formular_prueft_mit_dem_stand(self):
        self.note('gesperrt')
        self.assertInvalid('__all__', action=self.save, data={'fehlende': '2'})

    def test_zwischenstand(self):
        self.assertStates(a=OPEN, b=NOT_APPLICABLE)
        self.save(data={'fehlende': '2', 'bis': '3.5.2026'}, note='Rückfrage')
        record = self.record('a')
        self.assertEqual((record.data, record.note, record.completed_at),
                         ({'fehlende': 2, 'bis': '2026-05-03'}, 'Rückfrage', None))
        self.assertStates(a=OPEN, b=OPEN)

    def test_erledigen_mit_angaben(self):
        self.save(data={'fehlende': '2'})
        self.complete('a', data={'fehlende': '3'})
        self.assertEqual(self.record('a').data, {'fehlende': 3, 'bis': None})

    def test_nur_offene_schritte(self):
        self.complete('a', data={'fehlende': '1'})
        with self.assertRaises(StepNotOpen):
            self.save(data={'fehlende': '2'})
        self.assertEqual(self.record('a').data['fehlende'], 1)


class ReopenTest(ActionTestBase):
    """Wieder öffnen"""
    def test_falscher_entscheid(self):
        self.start(
            step('entscheid', form=MissingForm, outcomes=(Outcome('ja', 'Verlängern'), Outcome('nein', 'Beenden'))),
            step('umwandeln', 'entscheid', condition=outcome_is('entscheid', 'ja')),
            step('beenden', 'entscheid', condition=outcome_is('entscheid', 'nein')))
        self.complete('entscheid', outcome='nein', note='Telefonat', data={'fehlende': '2'})
        self.assertStates(entscheid=DONE, umwandeln=NOT_APPLICABLE, beenden=OPEN)
        engine.reopen_step(self.process, 'entscheid')
        self.assertStates(entscheid=OPEN, umwandeln=WAITING, beenden=WAITING)
        record = self.record('entscheid')
        self.assertEqual((record.note, record.data['fehlende']), ('Telefonat', 2))
        self.assertEqual((record.outcome, record.source, record.completed_by, record.completed_by_name),
                         ('', '', None, ''))

    def test_folgeschritte_bleiben_erledigt(self):
        self.start(step('a'), step('b', 'a'), step('c'))
        self.complete('a')
        self.complete('b')
        engine.reopen_step(self.process, 'a')
        self.assertStates(a=OPEN, b=DONE, c=OPEN)

    def test_durch_mail_erledigt(self):
        self.start(step('a'), step('b'))
        self.done('a', source=ProcessStep.MAIL)
        engine.reopen_step(self.process, 'a')
        self.assertStates(a=OPEN, b=OPEN)

    def test_nicht_moeglich(self):
        self.start(step('a'), step('b'))
        self.done('a', source=ProcessStep.AUTO)
        for key in 'ab':
            with self.subTest(key=key), self.assertRaises(ActionRejected):
                engine.reopen_step(self.process, key)
        self.assertStates(a=DONE, b=OPEN)


class CustomDueTest(ActionTestBase):
    """Eigene Frist"""
    def test_aufschieben_und_entfernen(self):
        self.start(step('a'), started_at=moment(3))
        with at(10):
            self.assertTrue(self.states()['a'].overdue)
            engine.set_custom_due(self.process, 'a', datetime.date(2026, 6, 10))
            state = self.states()['a']
            self.assertEqual((state.overdue, state.has_custom_due), (False, True))
            engine.set_custom_due(self.process, 'a', None)
            state = self.states()['a']
            self.assertEqual((state.due, state.has_custom_due), (datetime.date(2026, 5, 10), False))

    def test_wartender_schritt(self):
        self.start(step('a'), step('b', 'a'))
        engine.set_custom_due(self.process, 'b', datetime.date(2026, 6, 10))
        self.assertEqual(self.states()['b'].due, datetime.date(2026, 6, 10))

    def test_erledigter_schritt(self):
        self.start(step('a'), step('b'))
        self.complete('a')
        with self.assertRaises(StepNotOpen):
            engine.set_custom_due(self.process, 'a', datetime.date(2026, 6, 10))


class AssignTest(ActionTestBase):
    """Zuweisung"""
    def setUp(self):
        super().setUp()
        self.beat = self.manager('Beat')
        self.start(step('a'))

    def assertAssignee(self, member):
        self.process.refresh_from_db()
        self.assertEqual(self.process.assignee, member)

    def test_zuweisen_und_aufheben(self):
        self.assertAssignee(None)
        engine.assign(self.process, self.beat.member)
        self.assertAssignee(self.beat.member)
        self.assertNotIn(self.process, unassigned(Process.objects))
        engine.assign(self.process, None)
        self.assertAssignee(None)
        self.assertIn(self.process, unassigned(Process.objects))

    def test_unzulaessige_person(self):
        superuser = make_member('Sam', 'sam@e2e-test.local')
        User.objects.filter(pk=superuser.user_id).update(is_superuser=True)
        for member in (self.member, Member.objects.get(pk=superuser.pk)):
            with self.subTest(member=member), self.assertRaisesMessage(ActionRejected, 'keinen Zugriff'):
                engine.assign(self.process, member)
        self.assertAssignee(None)

    def test_zugriff_entzogen(self):
        engine.assign(self.process, self.beat.member)
        self.beat.user_permissions.clear()
        self.assertIn(self.process, unassigned(Process.objects))

    def test_ohne_gegenstand(self):
        Process.objects.update(subject_id=0)
        engine.assign(self.process, self.beat.member)
        self.assertAssignee(self.beat.member)


class EndTest(ActionTestBase):
    """Abschluss und Abbruch, Beendeten Prozess löschen"""
    def setUp(self):
        super().setUp()
        self.start(step('a'), step('b'))

    def test_ohne_begruendung(self):
        self.assertInvalid('reason', action=engine.abort, process=self.process, reason=' ')
        self.assertStatus(Process.RUNNING)

    def test_abbruch_von_hand(self):
        with at(5):
            engine.abort(self.process, ' Irrtum ')
        self.assertStatus(Process.ABORTED)
        self.assertEqual((self.process.end_reason, self.process.ended_at), ('Irrtum', moment(5)))
        self.assertFalse(self.process.abort_report_pending)

    def test_abbruch_ohne_gegenstand(self):
        Process.objects.update(subject_id=0)
        engine.abort(self.process, 'Abo gelöscht')
        self.assertStatus(Process.ABORTED)

    def test_beendet_ist_unveraenderlich(self):
        self.complete('a')
        engine.abort(self.process, 'Irrtum')
        before = Process.objects.values().get(), list(ProcessStep.objects.values())
        for action in (
            lambda: self.complete('b'), lambda: engine.save_step(self.process, 'b'),
            lambda: engine.reopen_step(self.process, 'a'),
            lambda: engine.set_custom_due(self.process, 'b', datetime.date(2026, 6, 10)),
            lambda: engine.assign(self.process, self.anna.member), lambda: engine.abort(self.process, 'Nochmals'),
        ):
            with self.assertRaisesMessage(ActionRejected, 'bereits beendet'):
                action()
        self.assertEqual((Process.objects.values().get(), list(ProcessStep.objects.values())), before)

    def test_loeschen(self):
        self.complete('a')
        ProcessMail.objects.create(process=self.process, step_key='a', sent_at=timezone.now(), subject='Hallo')
        with self.assertRaisesMessage(ActionRejected, 'laufender'):
            engine.delete(self.process)
        self.assertStatus(Process.RUNNING)
        engine.abort(self.process, 'Irrtum')
        engine.delete(self.process)
        for model in (Process, ProcessStep, ProcessMail):
            self.assertFalse(model.objects.exists(), model)


class AccessTest(ProcessMixin, TestCase):
    """Zugriff nur mit ausdrücklicher Zuweisung"""
    def test_zugewiesen(self):
        anna = self.manager('Anna')
        group = Group.objects.create(name='Prozesse')
        group.permissions.add(Permission.objects.get(codename='manage_processes'))
        beat = make_member('Beat', 'beat@e2e-test.local').user
        for user in (beat, anna):  # Anna doppelt, sie soll trotzdem nur einmal zur Auswahl stehen
            user.groups.add(group)
        for user in (anna, beat):
            self.assertTrue(can_manage(user))
        self.assertCountEqual(managers(), [anna.member, beat.member])

    def test_superuser_nur_mit_zuweisung(self):
        sam = make_member('Sam', 'sam@e2e-test.local').user
        User.objects.filter(pk=sam.pk).update(is_superuser=True)
        sam = User.objects.get(pk=sam.pk)
        self.assertTrue(sam.has_perm('gartenberg.manage_processes'))
        self.assertFalse(can_manage(sam))
        sam.user_permissions.add(Permission.objects.get(codename='manage_processes'))
        self.assertTrue(can_manage(sam))

    def test_ohne_zugriff(self):
        inactive = self.manager('Ida', is_active=False)
        left = self.manager('Lea')
        Member.objects.filter(user=left).update(deactivation_date=timezone.localdate())
        without_member = User.objects.create_user('technik')
        without_member.user_permissions.add(Permission.objects.get(codename='manage_processes'))
        for user in (self.member.user, inactive, left, without_member, AnonymousUser()):
            with self.subTest(user=user):
                self.assertFalse(can_manage(user))


class ConcurrencyTest(ProcessMixin, TransactionTestCase):
    """Gleichzeitige Bearbeitung"""
    def test_zwei_personen(self):
        anna, beat = self.manager('Anna'), self.manager('Beat')
        self.start(step('a'), step('b', 'a'))
        errors = []

        def complete_as_beat():
            try:
                engine.complete_step(self.process, 'a', beat, note='Beat')
            except Exception as error:
                errors.append(error)
            finally:
                connection.close()

        thread = threading.Thread(target=complete_as_beat)
        with transaction.atomic():
            engine.complete_step(self.process, 'a', anna, note='Anna')
            thread.start()
            self.wait_for_blocked_connection()
        thread.join(timeout=10)
        self.assertEqual([type(error) for error in errors], [StepNotOpen])
        record = self.record('a')
        self.assertEqual((record.completed_by, record.note), (anna, 'Anna'))

    def wait_for_blocked_connection(self):
        """Wartet, bis Beat an der Sperre von Anna ansteht; sonst bewiese der Test nichts."""
        deadline = time.monotonic() + 10
        with connection.cursor() as cursor:
            while time.monotonic() < deadline:
                # Nicht pg_stat_activity: Das bleibt innerhalb einer Transaktion auf dem Stand der ersten Abfrage
                cursor.execute(
                    'SELECT count(*) FROM pg_locks WHERE NOT granted AND pg_backend_pid() = ANY(pg_blocking_pids(pid))')
                if cursor.fetchone()[0]:
                    return
                time.sleep(0.02)
        self.fail('Die zweite Handlung wartet nicht auf die erste.')
