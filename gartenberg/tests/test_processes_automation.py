"""Stündliche und tägliche Aufgabe der Prozesse (openspec: process-automation)."""
import dataclasses
import datetime
import re
from unittest import mock

from django.contrib.auth.models import Group, Permission, User
from django.core import mail
from django.test import TestCase, override_settings
from juntagrico.entity.member import Member

from gartenberg.jobs.registry import jobs
from gartenberg.jobs.runner import run_due_jobs, run_job
from gartenberg.models import JobRun, Process, ProcessMail, ProcessStep
from gartenberg.processes import registry, types
from gartenberg.processes.definition import Start, Step
from gartenberg.processes.engine import (
    abort, assign, build_context, complete_step, delete, reconcile, save_step, set_custom_due,
)
from gartenberg.processes.mails import variable_values
from gartenberg.processes.types.example import SENT, WISH, ExampleProcess
from gartenberg.tests.processes_base import ProcessMixin, at, moment, noted, step
from gartenberg.tests.test_assignment_amount import make_member


def failing(context):
    """Scheitert nur beim Mitglied, in dessen Notizen es steht."""
    if 'defekt' in context.subject.notes:
        raise RuntimeError(f'Fehler bei {context.subject.get_name()}')
    return 'aktiv' in context.subject.notes


class AutomationTestBase(ProcessMixin, TestCase):
    JOB = 'processes-update'

    def run_update(self, status=JobRun.SUCCEEDED, preview=False):
        """Lässt die Aufgabe wie im Betrieb laufen und gibt den gespeicherten Lauf zurück."""
        run = run_job(jobs[self.JOB], preview=preview)
        run.refresh_from_db()
        self.assertEqual(run.status, status, run.result)
        return run

    def run_failing(self, **kwargs):
        with self.assertLogs('gartenberg', 'ERROR'):
            return self.run_update(JobRun.FAILED, **kwargs)

    def start_for(self, first_name, notes=''):
        """Laufender Prozess zu einem eigenen Mitglied."""
        member = make_member(first_name, f'{first_name.lower()}@e2e-test.local')
        Member.objects.filter(pk=member.pk).update(notes=notes)
        return Process.objects.create(
            type='test', key=first_name, subject_id=member.pk, member=member, member_name=member.get_name(),
            started_at=moment(1))

    def define_starting(self, *steps, key=None, **fields):
        """Prozessart mit einem Anlass zum Mitglied des Tests, sein Schlüssel ist die Notiz am Mitglied."""
        def candidates():
            self.member.refresh_from_db()
            return [Start(key or self.member.notes, self.member.pk, self.member, {'anlass': 'Kündigung'})]
        self.define(*(steps or [step('a')]), candidates=candidates, **fields)


class UpdateTest(AutomationTestBase):
    """Stündliche Aufgabe"""
    def test_gleicht_zuerst_ab_und_startet_dann(self):
        self.define_starting(step('aktivieren', detect=noted('aktiv')), step('b', 'aktivieren'), key='neu')
        beat = self.start_for('Beat', 'aktiv')
        run = self.run_update()
        self.assertEqual(beat.steps.get().source, ProcessStep.AUTO)
        new = Process.objects.get(key='neu')
        self.assertIn('1 laufende Prozesse geprüft, 1 gestartet, 1 mit erkannten Schritten', run.result)
        self.assertLess(run.log.index(f'Prozess {beat.pk} '), run.log.index(f'Prozess {new.pk} '))
        self.assertEqual(mail.outbox, [])

    def test_anzahlen(self):
        self.define(step('a', detect=noted('aktiv')))
        for name, notes in (('Ada', 'aktiv'), ('Beat', 'zurückgezogen'), ('Carla', 'zurückgezogen'), ('Dora', '')):
            self.start_for(name, notes)
        run = self.run_update()
        self.assertEqual(
            run.result, '4 laufende Prozesse geprüft, 0 gestartet, 0 mit erkannten Schritten, 1 abgeschlossen, '
                        '2 abgebrochen, 0 nicht beurteilbar.')
        self.assertEqual(Process.objects.filter(abort_report_pending=True).count(), 2)

    def test_ohne_prozessart(self):
        self.assertIn('0 laufende Prozesse geprüft, 0 gestartet', self.run_update().result)
        self.assertFalse(Process.objects.exists())

    def test_protokoll_ohne_personendaten(self):
        self.define_starting(step('a', detect=failing), key='neu')
        self.start_for('Beat', 'aktiv')
        self.start_for('Carla', 'zurückgezogen')
        self.start_for('Dora', 'defekt')
        run = self.run_failing()
        for text in ('Mia', 'Beat', 'Carla', 'Dora', 'Test', '@', 'aktiv ', 'defekt'):
            self.assertNotIn(text, run.log + run.result)


class StartTest(AutomationTestBase):
    """Automatischer Start"""
    def test_neuer_prozess(self):
        self.define_starting(key='3.5.')
        with at(3):
            run = self.run_update()
        process = Process.objects.get()
        self.assertEqual(
            (process.type, process.key, process.subject_id, process.member, process.member_name, process.data),
            ('test', '3.5.', self.member.pk, self.member, 'Mia Test', {'anlass': 'Kündigung'}))
        self.assertEqual((process.status, process.started_at, process.assignee, process.start_reported_at),
                         (Process.RUNNING, moment(3), None, None))
        self.assertIn(f'Prozess {process.pk} («test», Gegenstand {self.member.pk}, Mitglied {self.member.pk}): gestartet',
                      run.log)

    def test_zweiter_lauf(self):
        self.define_starting(key='3.5.')
        self.run_update()
        self.assertIn('0 gestartet', self.run_update().result)
        self.assertEqual(Process.objects.count(), 1)

    def test_erneuter_anlass(self):
        self.define_starting(obsolete=lambda context: 'Zurückgezogen' if not context.subject.notes else None)
        self.note('3.5.')
        self.run_update()
        abort(Process.objects.get(), 'Zurückgezogen')
        self.run_update()
        self.assertEqual(Process.objects.count(), 1)
        self.note('1.9.')
        self.run_update()
        self.assertEqual(list(Process.objects.order_by('id').values_list('key', 'status')),
                         [('3.5.', Process.ABORTED), ('1.9.', Process.RUNNING)])

    def test_abgeschlossen_startet_nicht_erneut(self):
        self.define_starting(step('a', detect=lambda context: True), key='3.5.')
        for _ in range(2):
            self.run_update()
        self.assertEqual(Process.objects.get().status, Process.COMPLETED)

    def test_geloescht_startet_erneut(self):
        self.define_starting(key='3.5.')
        self.run_update()
        process = Process.objects.get()
        abort(process, 'Irrtum')
        delete(process)
        self.run_update()
        self.assertEqual(Process.objects.get().status, Process.RUNNING)

    def test_bereits_erfuellter_schritt(self):
        self.define_starting(step('a', detect=noted('aktiv')), step('b', 'a'))
        self.note('aktiv')
        self.run_update()
        self.process = Process.objects.get()
        self.assertStates(a='done', b='open')
        self.assertEqual(self.record('a').source, ProcessStep.AUTO)

    def test_gleichzeitig_gestartet(self):
        """Ein anderer Lauf legt den Prozess an, nachdem dieser die vorhandenen gelesen hat."""
        start = Start('3.5.', self.member.pk, self.member)
        self.define(step('a'), candidates=lambda: [start, start])
        self.assertIn('1 gestartet', self.run_update().result)
        self.assertEqual(Process.objects.count(), 1)


class FailureTest(AutomationTestBase):
    """Fehler bleiben begrenzt, Nicht auffindbarer Gegenstand"""
    def test_ein_prozess_scheitert(self):
        self.define(step('a', detect=noted('aktiv')), step('b', 'a', detect=failing), step('c', 'b'))
        processes = [
            self.start_for('Ada', 'aktiv'), self.start_for('Beat', 'aktiv defekt'), self.start_for('Carla', 'aktiv')]
        run = self.run_failing()
        # Auch der erste Schritt des gescheiterten ist zurückgerollt
        self.assertEqual([process.steps.count() for process in processes], [2, 0, 2])
        self.assertIn(f'Fehlgeschlagen: Prozess {processes[1].pk} («test»', run.result)
        self.assertIn(f'Prozess {processes[1].pk} («test», Gegenstand {processes[1].subject_id}, '
                      f'Mitglied {processes[1].member_id}): fehlgeschlagen (RuntimeError)', run.log)
        self.assertIn('2 mit erkannten Schritten', run.result)

    def test_eine_prozessart_scheitert(self):
        def candidates():
            raise RuntimeError('Abfrage')
        self.define(step('a'), key='defekt', candidates=candidates)
        self.define_starting(key='neu')
        run = self.run_failing()
        self.assertEqual(Process.objects.get().key, 'neu')
        self.assertIn('Fehlgeschlagen: Prozessart «defekt»', run.result)

    def test_ein_start_scheitert(self):
        starts = [Start('x' * 201, 7, self.member), Start('neu', self.member.pk, self.member)]
        self.define(step('a'), candidates=lambda: starts)
        run = self.run_failing()
        self.assertEqual(Process.objects.get().key, 'neu')
        self.assertIn('Start von «test», Gegenstand 7', run.result)

    def test_abgleich_beim_start_scheitert(self):
        self.define_starting(step('a', detect=failing), key='neu')
        self.note('defekt')
        run = self.run_failing()
        self.assertIn(f'Prozess {Process.objects.get().pk} ', run.result)

    def test_gegenstand_geloescht(self):
        self.define(step('a', detect=lambda context: True))
        process = self.start_for('Beat')
        Member.objects.filter(pk=process.subject_id).delete()
        run = self.run_update()
        self.assertIn('1 nicht beurteilbar', run.result)
        self.assertIn(f'Prozess {process.pk} ', run.log)
        process.refresh_from_db()
        self.assertEqual(process.status, Process.RUNNING)


class PreviewTest(AutomationTestBase):
    """Vorschau"""
    def tables(self):
        return [list(model.objects.order_by('pk').values()) for model in (Process, ProcessStep)]

    def test_neue_prozessart(self):
        members = [make_member(f'Person{number}', f'p{number}@e2e-test.local') for number in range(12)]
        self.define(step('a'), candidates=lambda: [Start(str(member.pk), member.pk, member) for member in members])
        run = self.run_update(preview=True)
        self.assertIn('12 gestartet', run.result)
        self.assertEqual(re.findall(r'Neuer Prozess \(«test», Gegenstand \d+, Mitglied (\d+)\): gestartet', run.log),
                         [str(member.pk) for member in members])
        self.assertEqual(self.tables(), [[], []])

    def test_abgleich(self):
        self.define(step('a', detect=noted('aktiv')))
        completed, aborted = self.start_for('Ada', 'aktiv'), self.start_for('Beat', 'zurückgezogen')
        before = self.tables()
        run = self.run_update(preview=True)
        self.assertRegex(run.log, rf'Prozess {completed.pk} .*: abgeschlossen')
        self.assertRegex(run.log, rf'Prozess {aborted.pk} .*: abgebrochen')
        self.assertEqual(self.tables(), before)
        self.assertEqual(mail.outbox, [])

    def test_ablauf_bleibt_auch_bei_einem_fehler(self):
        self.define(step('a', detect=failing))
        completed, broken = self.start_for('Ada', 'aktiv'), self.start_for('Beat', 'defekt')
        before = self.tables()
        run = self.run_failing(preview=True)
        self.assertRegex(run.log, rf'Prozess {completed.pk} .*: abgeschlossen')
        self.assertRegex(run.log, rf'Prozess {broken.pk} .*: fehlgeschlagen')
        self.assertEqual(self.tables(), before)


class ReportTestBase(AutomationTestBase):
    """Anna bearbeitet Prozesse, Carla erhält die Meldungen zu nicht zugewiesenen; die Uhr steht auf dem 20.5."""
    JOB = 'processes-report'

    def setUp(self):
        super().setUp()
        clock = at(20)
        clock.start()
        self.addCleanup(clock.stop)
        self.anna, self.carla = self.manager('Anna').member, self.substitute('Carla')

    @staticmethod
    def substitute(first_name):
        member = make_member(first_name, f'{first_name.lower()}@e2e-test.local')
        member.user.user_permissions.add(Permission.objects.get(codename='receive_unassigned_processes'))
        return member

    def process(self, name, assignee=None, notes='', reported=True, **fields):
        """Laufender Prozess; `reported`: Sein Beginn ist schon gemeldet."""
        process = self.start_for(name, notes)
        Process.objects.filter(pk=process.pk).update(
            assignee=assignee, start_reported_at=moment(2) if reported else None, **fields)
        process.refresh_from_db()
        return process

    def report(self, **kwargs):
        """Führt die Aufgabe aus und gibt die Mails nach Vorname der Empfänger zurück, je höchstens eine."""
        mail.outbox.clear()
        self.last_run = self.run_update(**kwargs)
        reports = [message for message in mail.outbox if ' - Prozesse: ' in message.subject]  # ohne die Fehlermail
        bodies = {message.to[0].split('@')[0]: message.body for message in reports}
        self.assertEqual(len(bodies), len(reports))
        return bodies

    def report_failing(self, **kwargs):
        with self.assertLogs('gartenberg', 'ERROR'):
            return self.report(status=JobRun.FAILED, **kwargs)


class DailyTest(ReportTestBase):
    """Tägliche Aufgabe"""
    def trigger(self, hour):
        """Löst wie der Cronjob aus, nur mit den Aufgaben der Prozesse."""
        mine = {name: job for name, job in jobs.items() if name.startswith('processes-')}
        with mock.patch.dict(jobs, mine, clear=True), at(20, hour=hour, minute=17):
            return [(run.job, run.status) for run in run_due_jobs()]

    def test_am_morgen(self):
        self.define_starting(step('a'), key='neu')
        due = self.process('Beat')
        expired = self.process('Dora', status=Process.COMPLETED, ended_at=moment(1) - datetime.timedelta(days=800))
        self.assertEqual(self.trigger(5), [('processes-update', JobRun.SUCCEEDED)])
        self.assertEqual(mail.outbox, [])
        self.assertEqual(self.trigger(6), [('processes-update', JobRun.SUCCEEDED), ('processes-report', JobRun.SUCCEEDED)])
        message, = mail.outbox
        self.assertIn(f'/manage/processes/{Process.objects.get(key="neu").pk}', message.body)
        self.assertIn(f'/manage/processes/{due.pk}', message.body)
        self.assertFalse(Process.objects.filter(pk=expired.pk).exists())

    def test_neuer_anlass_im_selben_ausloesen(self):
        self.define_starting(step('a'), key='neu')
        self.trigger(6)
        self.assertIn('Neue Prozesse:', mail.outbox[0].body)

    def test_stuendliche_aufgabe_schlaegt_fehl(self):
        def candidates():
            raise RuntimeError('Abfrage')
        self.define(step('a'), candidates=candidates)
        self.process('Beat')
        with self.assertLogs('gartenberg', 'ERROR'):
            self.assertEqual(self.trigger(6), [('processes-update', JobRun.FAILED), ('processes-report', JobRun.SUCCEEDED)])
        self.assertIn('Fällige Schritte:', '\n'.join(message.body for message in mail.outbox))

    def test_anzahlen_ohne_personendaten(self):
        self.define(step('a', detect=failing))
        self.process('Beat', reported=False)
        self.process('Dora', notes='defekt')
        self.process('Emil', status=Process.ABORTED, ended_at=moment(3), end_reason='Zurückgezogen', abort_report_pending=True)
        self.report()
        self.assertEqual(self.last_run.result, '1 neue Prozesse, 2 fällige Schritte, 1 Abbrüche; 1 Mails, 0 Prozesse gelöscht.')
        self.assertIn(f'Mail an Mitglied {self.carla.pk}: 1 neue Prozesse, 2 fällige Schritte, 1 Abbrüche', self.last_run.log)
        for text in ('Carla', 'Beat', 'Dora', 'Emil', 'Test', '@', 'defekt', 'Zurückgezogen'):
            self.assertNotIn(text, self.last_run.log + self.last_run.result)


class RecipientTest(ReportTestBase):
    """Empfänger der Meldungen"""
    def setUp(self):
        super().setUp()
        self.define(step('a'))

    def test_zugewiesen_und_nicht_zugewiesen(self):
        self.process('Beat', assignee=self.anna)
        self.process('Dora')
        bodies = self.report()
        self.assertEqual(set(bodies), {'anna', 'carla'})
        self.assertIn('Beat Test', bodies['anna'])
        self.assertNotIn('Dora Test', bodies['anna'])
        self.assertIn('Dora Test', bodies['carla'])
        self.assertNotIn('Beat Test', bodies['carla'])

    def test_beides_in_einer_mail(self):
        self.anna.user.user_permissions.add(Permission.objects.get(codename='receive_unassigned_processes'))
        self.process('Beat', assignee=self.anna)
        self.process('Dora')
        self.assertEqual(self.report()['anna'].count('fällig am'), 2)

    def test_zugriff_entzogen(self):
        self.process('Beat', assignee=self.anna)
        self.anna.user.user_permissions.clear()
        self.assertEqual(set(self.report()), {'carla'})

    def test_ueber_eine_gruppe_und_superuser_ohne_zuweisung(self):
        group = Group.objects.create(name='Prozesse')
        group.permissions.add(Permission.objects.get(codename='receive_unassigned_processes'))
        make_member('Gina', 'gina@e2e-test.local').user.groups.add(group)
        sam = make_member('Sam', 'sam@e2e-test.local').user
        User.objects.filter(pk=sam.pk).update(is_superuser=True)
        self.process('Beat')
        self.assertEqual(set(self.report()), {'carla', 'gina'})

    def test_niemand_zugewiesen(self):
        self.carla.user.user_permissions.clear()
        new = self.process('Beat', reported=False)
        self.assertEqual(self.report(), {})
        self.assertIn('Die Berechtigung «Meldung nicht zugewiesener Prozesse erhalten» ist niemandem zugewiesen.',
                      self.last_run.result)
        self.assertIn(f'Prozess {new.pk} ', self.last_run.log)
        # Wer die Berechtigung später erhält, erfährt noch davon
        self.carla.user.user_permissions.add(Permission.objects.get(codename='receive_unassigned_processes'))
        self.assertIn('Neue Prozesse:', self.report()['carla'])

    def test_niemand_zugewiesen_aber_nichts_zu_melden(self):
        self.carla.user.user_permissions.clear()
        self.process('Beat', assignee=self.anna)
        self.assertEqual(set(self.report()), {'anna'})
        self.assertNotIn('Berechtigung', self.last_run.result)


class ContentTest(ReportTestBase):
    """Inhalt der Meldung"""
    def test_alles_in_einer_mail(self):
        self.define(step('a', due=lambda context: moment(18).date()), step('b'), label='Kündigung & "Rückgabe"')
        new, other = self.process('Beat', reported=False), self.process('Dora')
        gone = self.process('Emil', status=Process.ABORTED, ended_at=moment(3), end_reason='Kündigung zurückgezogen',
                            abort_report_pending=True)
        body = self.report()['carla']
        self.assertEqual(mail.outbox[0].subject, 'GartenBerg - Prozesse: 1 neu, 4 fällig, 1 abgebrochen')
        link = 'https://example.com/manage/processes/{}'.format
        new_part, due_part = body.split('Fällige Schritte:')
        due_part, aborted_part = due_part.split('Abgebrochen, weil der Anlass weggefallen ist:')
        self.assertIn(f'- Kündigung & "Rückgabe", Beat Test\n  {link(new.pk)}\n', new_part)
        self.assertNotIn('Dora', new_part)
        self.assertIn(f'- A, fällig am 18.05.2026\n  Kündigung & "Rückgabe", Dora Test\n  {link(other.pk)}\n', due_part)
        # Die längste Fälligkeit zuerst, ohne eigene Regel 7 Tage nach Beginn
        self.assertEqual(re.findall(r'fällig am (\S+)', due_part), ['08.05.2026'] * 2 + ['18.05.2026'] * 2)
        self.assertIn(f'- Kündigung & "Rückgabe", Emil Test: Kündigung zurückgezogen\n  {link(gone.pk)}\n', aborted_part)

    def test_nur_offene_faellige(self):
        past, future = (lambda context: moment(1).date()), (lambda context: moment(21).date())
        self.define(step('a', due=past), step('warten', 'a', due=past), step('spaeter', due=future),
                    step('heute', due=lambda context: context.today))
        self.process('Beat')
        body = self.report()['carla']
        self.assertEqual(re.findall(r'- (\w+), fällig', body), ['A', 'Heute'])

    def test_nichts_zu_melden(self):
        self.define(step('a', due=lambda context: moment(21).date()))
        self.process('Beat')
        self.assertEqual(self.report(), {})
        self.assertEqual(self.last_run.result, '0 neue Prozesse, 0 fällige Schritte, 0 Abbrüche; 0 Mails, 0 Prozesse gelöscht.')

    def test_von_hand_abgebrochen(self):
        self.define(step('a'))
        abort(self.process('Beat'), 'Irrtum')
        self.assertEqual(self.report(), {})

    def test_bereits_abgeschlossen(self):
        self.define(step('a'))
        self.process('Beat', reported=False, status=Process.COMPLETED, ended_at=moment(3))
        self.assertIn('Beat Test (bereits abgeschlossen)', self.report()['carla'])

    def test_prozessart_entfernt(self):
        process = self.process('Beat', reported=False)
        self.assertIn('- test, Beat Test', self.report()['carla'])
        self.assertIn(f'Prozess {process.pk} ', self.last_run.log)


class RepetitionTest(ReportTestBase):
    """Wiederholung der Meldungen"""
    def setUp(self):
        super().setUp()
        self.define(step('a'))

    def test_faellige_taeglich_neue_einmal(self):
        process = self.process('Beat', reported=False)
        self.assertIn('Neue Prozesse:', self.report()['carla'])
        body = self.report()['carla']
        self.assertNotIn('Neue Prozesse:', body)
        self.assertIn('Fällige Schritte:', body)
        set_custom_due(process, 'a', moment(25).date())
        self.assertEqual(self.report(), {})

    def test_versand_gescheitert(self):
        process = self.process('Beat', reported=False, notes='zurückgezogen')
        reconcile(process)
        error = OSError('carla@e2e-test.local abgelehnt')
        with mock.patch('django.core.mail.backends.locmem.EmailBackend.send_messages', side_effect=error):
            self.report_failing()
        self.assertIn(f'Fehlgeschlagen: Mail an Mitglied {self.carla.pk}.', self.last_run.result)
        self.assertNotIn('@', self.last_run.log + self.last_run.result)
        body = self.report()['carla']
        self.assertIn('Neue Prozesse:', body)
        self.assertIn('Abgebrochen', body)
        self.assertEqual(self.report(), {})

    def test_nicht_versendet_ohne_fehler(self):
        self.process('Beat', reported=False)
        with mock.patch('django.core.mail.backends.locmem.EmailBackend.send_messages', return_value=0):
            self.report_failing()
        self.assertIn('Neue Prozesse:', self.report()['carla'])

    def test_eine_mail_scheitert(self):
        """Die übrigen gehen hinaus; als gemeldet gilt, was mindestens eine Person erhalten hat."""
        self.substitute('Gina')
        self.process('Beat', reported=False)
        own = self.process('Dora', assignee=self.anna, reported=False)
        send = mail.backends.locmem.EmailBackend.send_messages

        def refuse(backend, messages):
            if messages[0].to[0].split('@')[0] in ('anna', 'carla'):
                raise OSError('abgelehnt')
            return send(backend, messages)
        with mock.patch('django.core.mail.backends.locmem.EmailBackend.send_messages', refuse):
            self.assertEqual(set(self.report_failing()), {'gina'})
        self.assertEqual(list(Process.objects.filter(start_reported_at=None)), [own])

    def test_abbruch_einmal(self):
        process = self.process('Beat', notes='zurückgezogen')
        reconcile(process)
        self.assertIn('Kündigung zurückgezogen', self.report()['carla'])
        self.assertEqual(self.report(), {})

    def test_zuweisung_vor_der_meldung(self):
        process = self.process('Beat', reported=False)
        assign(process, self.anna)
        self.assertEqual(set(self.report()), {'anna'})


class ReportFailureTest(ReportTestBase):
    """Fehler bleiben begrenzt, Nicht auffindbarer Gegenstand"""
    def due(self, context):
        if 'defekt' in context.subject.notes:
            raise RuntimeError('Regel')
        return context.today

    def test_ein_prozess_scheitert(self):
        self.define(step('a', due=self.due))
        broken, fine = self.process('Beat', notes='defekt', reported=False), self.process('Dora')
        body = self.report_failing()['carla']
        self.assertIn(f'Fehlgeschlagen: Prozess {broken.pk} («test»', self.last_run.result)
        self.assertIn('Dora Test', body)
        self.assertIn('- Testablauf, Beat Test', body)  # der Beginn lässt sich trotzdem melden
        self.assertIn(f'/{fine.pk}', body)

    def test_gegenstand_geloescht(self):
        self.define(step('a'))
        process = self.process('Beat')
        Member.objects.filter(pk=process.subject_id).delete()
        self.assertEqual(self.report(), {})
        self.assertIn(f'Prozess {process.pk} ', self.last_run.log)


class RetentionTest(ReportTestBase):
    """Aufbewahrung"""
    def setUp(self):
        super().setUp()
        self.define(step('a', due=lambda context: None))

    def ended(self, name, status, *ended_at):
        return self.process(name, status=status, ended_at=datetime.datetime(*ended_at, tzinfo=datetime.UTC))

    def test_frist(self):
        old = self.ended('Ada', Process.COMPLETED, 2024, 4, 20)
        ProcessStep.objects.create(process=old, key='a', label='A')
        ProcessMail.objects.create(process=old, step_key='a', sent_at=moment(1), sent_by_name='Anna', subject='Hallo')
        self.ended('Beat', Process.ABORTED, 2024, 6, 20)
        self.process('Dora', started_at=datetime.datetime(2023, 11, 20, tzinfo=datetime.UTC))
        self.report()
        self.assertEqual(set(Process.objects.values_list('key', flat=True)), {'Beat', 'Dora'})
        self.assertFalse(ProcessStep.objects.exists() or ProcessMail.objects.exists())
        self.assertIn('1 Prozesse gelöscht', self.last_run.result)
        self.assertIn(f'Prozess {old.pk} ', self.last_run.log)

    def test_auf_den_tag(self):
        self.ended('Ada', Process.COMPLETED, 2024, 5, 19)
        self.ended('Beat', Process.COMPLETED, 2024, 5, 21)
        self.report()
        self.assertEqual(Process.objects.get().key, 'Beat')

    def test_loeschen_scheitert(self):
        broken = self.ended('Ada', Process.COMPLETED, 2024, 1, 1)
        self.ended('Beat', Process.COMPLETED, 2024, 1, 1)

        def refuse(process):
            if process.pk == broken.pk:
                raise RuntimeError('gesperrt')
            delete(process)
        with mock.patch('gartenberg.processes.automation.delete', refuse):
            self.report_failing()
        self.assertEqual(Process.objects.get(), broken)
        self.assertIn(f'Fehlgeschlagen: Prozess {broken.pk} ', self.last_run.result)


class ReportPreviewTest(ReportTestBase):
    """Vorschau der täglichen Aufgabe"""
    def test_zaehlt_nur(self):
        self.define(step('a'))
        self.process('Beat', reported=False)
        self.process('Dora', assignee=self.anna)
        self.process('Emil', status=Process.ABORTED, ended_at=moment(3), abort_report_pending=True)
        expired = self.process('Fritz', status=Process.COMPLETED, ended_at=moment(1) - datetime.timedelta(days=800))
        before = [list(model.objects.order_by('pk').values()) for model in (Process, ProcessStep)]
        self.assertEqual(self.report(preview=True), {})
        self.assertEqual(self.last_run.result, '1 neue Prozesse, 2 fällige Schritte, 1 Abbrüche; 2 Mails, 1 Prozesse gelöscht.')
        self.assertRegex(self.last_run.log, rf'Prozess {expired.pk} .*: gelöscht')
        self.assertEqual([list(model.objects.order_by('pk').values()) for model in (Process, ProcessStep)], before)


class ExampleProcessTest(AutomationTestBase):
    """Beispielprozess"""
    def start_example(self, notes=WISH, **fields):
        registry.register(ExampleProcess())
        Member.objects.filter(pk=self.member.pk).update(notes=notes, **fields)
        self.run_update()
        self.process = Process.objects.get()
        return self.manager('Anna')

    def test_nur_wenn_eingeschaltet(self):
        for enabled, expected in ((False, []), (True, ['example'])):
            with self.subTest(enabled=enabled), override_settings(EXAMPLE_PROCESS=enabled):
                registry.process_types.clear()
                types.install()
                self.assertEqual(list(registry.process_types), expected)

    def test_startet_nur_mit_der_notiz(self):
        registry.register(ExampleProcess())
        self.run_update()
        self.assertFalse(Process.objects.exists())
        self.note(WISH)
        self.run_update()
        self.assertEqual(Process.objects.get().member, self.member)
        self.note('')
        self.run_update()
        self.assertEqual(Process.objects.get().status, Process.ABORTED)

    def test_zusage_mit_kindern(self):
        user = self.start_example(notes=f'{WISH}, {SENT}', mobile_phone='079 555 01 01')
        with at(3):
            save_step(self.process, 'termin', data={'date': '2026-05-20', 'children': '2'})
            self.assertStates(termin='open', unterlagen='done', bestaetigung='waiting', zusage='waiting',
                              fuehrung='waiting', kinder='waiting', warteliste='waiting', ablegen='waiting')
            complete_step(self.process, 'termin', user, data={'date': '2026-05-20', 'children': '2'})
            complete_step(self.process, 'zusage', user, outcome='ja')
            self.assertStates(termin='done', unterlagen='done', bestaetigung='open', zusage='done', fuehrung='open',
                              kinder='open', warteliste='not_applicable', ablegen='waiting')
            self.assertEqual(self.states()['fuehrung'].due, moment(20).date())
            for key in ('bestaetigung', 'fuehrung', 'kinder', 'ablegen'):
                complete_step(self.process, key, user)
        self.assertStatus(Process.COMPLETED)

    def test_absage_und_hindernis(self):
        user = self.start_example()
        with at(3):
            complete_step(self.process, 'termin', user, data={'date': '2026-05-20', 'children': '0'})
            complete_step(self.process, 'zusage', user, outcome='nein', note='Keine Zeit')
        states = self.states()
        self.assertEqual([states[key].status for key in ('fuehrung', 'kinder', 'warteliste')],
                         ['not_applicable', 'not_applicable', 'open'])
        self.assertIsNone(states['warteliste'].due)
        context = build_context(self.process)
        self.assertIn('Mobilnummer', context.definition.step('fuehrung').obstacle(context))

    def test_verwendet_jede_moeglichkeit(self):
        for field in dataclasses.fields(Step):
            if field.default is not dataclasses.MISSING:
                with self.subTest(field=field.name):
                    self.assertTrue(any(getattr(step, field.name) != field.default for step in ExampleProcess.steps))

    def test_variablen(self):
        user = self.start_example()
        values = variable_values(build_context(self.process), user.member)
        self.assertIsNone(values['datum der führung'])
        with at(3):
            save_step(self.process, 'termin', data={'date': '2026-05-20', 'children': '0'})
        values = variable_values(build_context(Process.objects.get()), user.member)
        self.assertEqual(values['datum der führung'], '20. Mai 2026')
        self.assertEqual(values['webseite'].address, 'https://www.gartenberg.ch')

    def test_informationen_und_links(self):
        self.start_example()
        context = build_context(self.process)
        shown = context.definition.info(context) + context.definition.step('termin').info(context)
        self.assertIn('Mia Test', [info.value for info in shown])
        self.assertIn(f'/{self.member.pk}/', context.definition.step('unterlagen').links(context)[0][1])
