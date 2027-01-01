"""Stündliche Aufgabe der Prozesse (openspec: process-automation)."""
import dataclasses
import re

from django.core import mail
from django.test import TestCase, override_settings
from juntagrico.entity.member import Member

from gartenberg.jobs.registry import jobs
from gartenberg.jobs.runner import run_job
from gartenberg.models import JobRun, Process, ProcessStep
from gartenberg.processes import registry, types
from gartenberg.processes.definition import Start, Step
from gartenberg.processes.engine import abort, build_context, complete_step, delete, save_step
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
    def run_update(self, status=JobRun.SUCCEEDED, preview=False):
        """Lässt die Aufgabe wie im Betrieb laufen und gibt den gespeicherten Lauf zurück."""
        run = run_job(jobs['processes-update'], preview=preview)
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
