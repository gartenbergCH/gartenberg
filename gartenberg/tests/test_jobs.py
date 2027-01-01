"""Wiederkehrende Aufgaben (openspec: scheduled-jobs)."""
import datetime
import re
import subprocess
import sys
from importlib import import_module
from io import StringIO
from unittest import mock
from zoneinfo import ZoneInfo

from django.apps import apps
from django.contrib.auth.models import Group, Permission, User
from django.core import mail
from django.core.management import call_command, get_commands
from django.core.management.base import CommandError
from django.db import transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from juntagrico.entity.jobs import AreaCoordinator, Assignment, RecuringJob

from gartenberg.jobs import registry
from gartenberg.jobs.recipients import Mailing, MailNotSent, mail_to_permission
from gartenberg.jobs.registry import daily_job, hourly_job, monthly_job, weekly_job
from gartenberg.jobs.runner import run_due_jobs, run_job, start_in_background
from gartenberg.models import JobRun
from gartenberg.tests.test_assignment_amount import STORAGES, Fixtures, make_member

ZURICH = ZoneInfo('Europe/Zurich')
DAY = datetime.date(2026, 12, 30)

MAIL_DOWN = mock.patch('django.core.mail.backends.locmem.EmailBackend.send_messages', side_effect=OSError('Mail'))


def at(hour, minute=17, day=DAY):
    """Hält die Uhr auf einer Schweizer Zeit an."""
    now = datetime.datetime.combine(day, datetime.time(hour, minute), ZURICH).astimezone(datetime.UTC)
    return mock.patch('django.utils.timezone.now', return_value=now)


class JobTestBase(TestCase):
    def setUp(self):
        # Nur die Aufgaben des Tests, nicht jene aus gartenberg/scheduled.py
        patcher = mock.patch.dict(registry.jobs, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def add_job(self, name='test', hour=6, preview=None, register=daily_job, **kwargs):
        """Registriert eine Aufgabe; `kwargs` wie bei `Mock`, etwa `side_effect` für einen Fehler."""
        func = mock.Mock(**{'return_value': 'erledigt', **kwargs})
        start = () if register is hourly_job else (hour,)
        register(name, f'Aufgabe {name}', *start, preview=preview)(func)
        return func

    def add_failing_job(self, name='test', reason='Depot fehlt'):
        return self.add_job(name, side_effect=RuntimeError(reason))

    def trigger(self, *args, **kwargs):
        with at(*args, **kwargs):
            return run_due_jobs()

    def trigger_failing(self, *args, **kwargs):
        with self.assertLogs('gartenberg.jobs.runner', 'ERROR') as logs:
            self.trigger(*args, **kwargs)
        return logs.output


class RegistryTest(JobTestBase):
    def test_doppelter_name(self):
        first = self.add_job()
        with self.assertRaisesMessage(ValueError, '«test»'):
            self.add_job()
        self.assertIs(registry.jobs['test'].run, first)

    def test_ungueltige_startstunde(self):
        with self.assertRaises(ValueError):
            self.add_job(hour=24)
        self.assertEqual(registry.jobs, {})


class DailyTest(JobTestBase):
    def test_ab_der_startstunde(self):
        job = self.add_job()
        for hour, calls in ((5, 0), (6, 1), (7, 1)):
            self.trigger(hour)
            self.assertEqual(job.call_count, calls, hour)

    def test_ausfall_am_morgen(self):
        job = self.add_job()
        self.trigger(9)
        job.assert_called_once()

    def test_verpasste_vortage_werden_nicht_nachgeholt(self):
        job = self.add_job()
        self.trigger(6)
        self.trigger(6, day=DAY + datetime.timedelta(days=3))
        self.assertEqual(job.call_count, 2)
        self.assertFalse(JobRun.objects.filter(due_date=DAY + datetime.timedelta(days=2)).exists())

    def test_sommerzeit(self):
        self.add_job()
        for day in (datetime.date(2026, 1, 15), datetime.date(2026, 7, 15)):
            with self.subTest(day=day):
                self.assertEqual(self.trigger(5, day=day), [])
                self.assertEqual([run.due_date for run in self.trigger(6, day=day)], [day])

    def test_tag_gilt_in_schweizer_zeit(self):
        self.add_job(hour=0)
        self.trigger(0)  # in UTC noch der Vortag
        self.assertEqual(JobRun.objects.get().due_date, DAY)


class HourlyTest(JobTestBase):
    """Stündliche Ausführung"""
    def setUp(self):
        super().setUp()
        self.job = self.add_job(register=hourly_job)

    def due(self, *args, **kwargs):
        return [(run.due_date, run.due_hour) for run in self.trigger(*args, **kwargs)]

    def test_jede_stunde_einmal(self):
        self.assertEqual([self.due(hour) for hour in (13, 14, 15)], [[(DAY, 13)], [(DAY, 14)], [(DAY, 15)]])
        self.assertEqual(self.due(15, 40), [])
        self.assertEqual(self.job.call_count, 3)

    def test_rund_um_die_uhr(self):
        for hour in range(24):
            self.assertEqual(self.due(hour), [(DAY, hour)])

    def test_ausfall_wird_nicht_nachgeholt(self):
        self.trigger(9)
        self.assertEqual(self.due(13), [(DAY, 13)])
        self.assertEqual(self.job.call_count, 2)

    def test_gleiche_stunde_am_naechsten_tag(self):
        following = DAY + datetime.timedelta(days=1)
        self.trigger(14)
        self.assertEqual(self.due(14, day=following), [(following, 14)])

    def test_nach_einem_fehler_in_der_naechsten_stunde(self):
        self.job.side_effect = RuntimeError('Abbruch')
        self.trigger_failing(13)
        self.job.side_effect = None
        self.assertEqual(self.due(13, 40), [])
        self.assertEqual(self.due(14), [(DAY, 14)])

    def test_gleichzeitiges_ausloesen(self):
        inner = []
        self.job.side_effect = lambda log: inner.append(run_due_jobs()) or 'erledigt'
        self.trigger(14)
        self.assertEqual(inner, [[]])
        self.job.assert_called_once()

    def test_von_hand_ersetzt_den_automatischen_lauf_nicht(self):
        with at(14, 5):
            run_job(registry.jobs['test'])
        self.assertEqual(self.due(14), [(DAY, 14)])

    def test_zeitumstellung_im_herbst(self):
        """Die Stunde von 2 bis 3 Uhr gibt es zweimal, gelaufen wird nur einmal."""
        runs = []
        for hour in (0, 1, 2):  # UTC; in der Schweiz 2, 2 und 3 Uhr
            now = datetime.datetime(2026, 10, 25, hour, 17, tzinfo=datetime.UTC)
            with mock.patch('django.utils.timezone.now', return_value=now):
                runs.append([run.due_hour for run in run_due_jobs()])
        self.assertEqual(runs, [[2], [], [3]])


@override_settings(CONTACTS={'general': 'info@e2e-test.local'})
class HourlyFailureMailTest(JobTestBase):
    """Fehlermail einer stündlichen Aufgabe"""
    def setUp(self):
        super().setUp()
        self.job = self.add_job(register=hourly_job)

    def run_at(self, hour, fails=True, manual=False):
        """Löst einen Lauf aus und gibt die Zahl der dabei versendeten Mails zurück."""
        mail.outbox.clear()
        self.job.side_effect = RuntimeError('Abbruch') if fails else None
        with at(hour), mock.patch('gartenberg.jobs.runner.logger'):
            run, = [run_job(registry.jobs['test'])] if manual else run_due_jobs()
        self.assertEqual(run.status, JobRun.FAILED if fails else JobRun.SUCCEEDED)
        return len(mail.outbox)

    def test_dauerhafte_stoerung(self):
        self.assertEqual([self.run_at(hour) for hour in range(9, 17)], [1] + [0] * 7)
        self.assertEqual(JobRun.objects.filter(status=JobRun.FAILED, result='Abbruch').count(), 8)

    def test_erneuter_fehler_nach_einem_erfolg(self):
        self.assertEqual([self.run_at(9), self.run_at(10, fails=False), self.run_at(11), self.run_at(12)], [1, 0, 1, 0])

    def test_von_hand_wird_immer_gemeldet_und_zaehlt_nicht(self):
        self.assertEqual(self.run_at(8, manual=True), 1)
        self.assertEqual(self.run_at(9), 1)
        self.assertEqual(self.run_at(9, manual=True), 1)
        self.run_at(9, fails=False, manual=True)
        self.assertEqual(self.run_at(10), 0)

    def test_abgebrochener_lauf_zaehlt_als_erster_fehler(self):
        with at(8):
            JobRun.objects.create(job='test', due_date=DAY, due_hour=8, started_at=timezone.now())
        self.assertEqual(self.run_at(10), 1)
        self.assertIn('Abgebrochen', mail.outbox[0].body)
        self.assertEqual(self.run_at(11), 0)

    def test_abgebrochener_lauf_nach_einem_fehler(self):
        self.run_at(8)
        with at(9):
            JobRun.objects.create(job='test', due_date=DAY, due_hour=9, started_at=timezone.now())
        self.assertEqual(self.run_at(11), 0)

    def test_mailserver_beim_ersten_fehler_nicht_erreichbar(self):
        with MAIL_DOWN:
            self.assertEqual([self.run_at(9), self.run_at(10)], [0, 0])
        self.assertEqual(self.run_at(11), 1)
        self.assertIn('30.12.2026 09:17', mail.outbox[0].body)
        self.assertEqual(self.run_at(12), 0)

    def test_nachgeholt_auch_nach_einem_erfolg(self):
        with MAIL_DOWN:
            self.run_at(9)
        self.assertEqual([self.run_at(10, fails=False), self.run_at(11)], [1, 1])

    def test_andere_aufgabe_unterdrueckt_die_mail_nicht(self):
        with at(8):
            JobRun.objects.create(job='andere', due_date=DAY, due_hour=8, started_at=timezone.now(),
                                  finished_at=timezone.now(), status=JobRun.FAILED)
        self.assertEqual(self.run_at(9), 1)

    def test_taegliche_aufgabe_meldet_jeden_fehler(self):
        registry.jobs.clear()
        self.add_failing_job()
        for days in (0, 1):
            self.trigger_failing(6, day=DAY + datetime.timedelta(days=days))
        self.assertEqual(len(mail.outbox), 2)


class WeeklyTest(JobTestBase):
    MONDAY = datetime.date(2026, 11, 16)
    TUESDAY = MONDAY + datetime.timedelta(days=1)

    def setUp(self):
        super().setUp()
        self.job = self.add_job(register=weekly_job)

    def due_dates(self, *triggers):
        return [[run.due_date for run in self.trigger(hour, day=day)] for hour, day in triggers]

    def test_am_montag(self):
        self.assertEqual(self.due_dates((5, self.MONDAY), (6, self.MONDAY), (6, self.TUESDAY)), [[], [self.MONDAY], []])

    def test_montag_ausgefallen(self):
        self.assertEqual(self.due_dates((0, self.TUESDAY), (6, self.TUESDAY)), [[self.MONDAY], []])

    def test_sonntag_gehoert_zur_woche_davor(self):
        sunday = self.MONDAY + datetime.timedelta(days=6)
        self.assertEqual(self.due_dates((0, sunday), (6, sunday + datetime.timedelta(days=1))),
                         [[self.MONDAY], [self.MONDAY + datetime.timedelta(days=7)]])

    def test_ganze_woche_ausgefallen(self):
        self.due_dates((6, self.MONDAY - datetime.timedelta(days=14)))
        self.assertEqual(self.due_dates((5, self.MONDAY), (6, self.MONDAY), (7, self.MONDAY)), [[], [self.MONDAY], []])

    def test_montag_im_vorjahr(self):
        monday = datetime.date(2026, 12, 28)
        self.assertEqual(self.due_dates((6, datetime.date(2027, 1, 1)), (6, datetime.date(2027, 1, 3))), [[monday], []])

    def test_sommerzeit(self):
        # Am Sonntag vor diesen Montagen wurde die Uhr umgestellt
        for monday in (datetime.date(2026, 3, 30), datetime.date(2026, 10, 26)):
            with self.subTest(monday=monday):
                self.assertEqual(self.due_dates((5, monday), (6, monday)), [[], [monday]])

    def test_nach_einem_fehler_erst_in_der_naechsten_woche_oder_von_hand(self):
        self.job.side_effect = RuntimeError('Depot fehlt')
        self.trigger_failing(6, day=self.MONDAY)
        self.job.side_effect = None
        self.assertEqual(self.due_dates((6, self.TUESDAY)), [[]])
        with at(7, day=self.TUESDAY):
            self.assertEqual(run_job(registry.jobs['test']).status, JobRun.SUCCEEDED)
        following = self.MONDAY + datetime.timedelta(days=7)
        self.assertEqual(self.due_dates((6, following)), [[following]])


class MonthlyTest(JobTestBase):
    FIRST = datetime.date(2026, 2, 1)

    def setUp(self):
        super().setUp()
        self.add_job(register=monthly_job)

    def due_dates(self, *triggers):
        return [[run.due_date for run in self.trigger(hour, day=day)] for hour, day in triggers]

    def test_am_ersten(self):
        self.assertEqual(self.due_dates((5, self.FIRST), (6, self.FIRST), (6, self.FIRST.replace(day=2))),
                         [[], [self.FIRST], []])

    def test_erster_ausgefallen(self):
        self.assertEqual(self.due_dates((0, self.FIRST.replace(day=2)), (6, self.FIRST.replace(day=28))),
                         [[self.FIRST], []])

    def test_ganzer_monat_ausgefallen(self):
        self.due_dates((6, datetime.date(2025, 12, 1)))
        self.assertEqual(self.due_dates((5, self.FIRST), (6, self.FIRST)), [[], [self.FIRST]])
        self.assertFalse(JobRun.objects.filter(due_date=datetime.date(2026, 1, 1)).exists())

    def test_jahreswechsel_und_sommerzeit(self):
        for first in (datetime.date(2026, 7, 1), datetime.date(2027, 1, 1)):
            with self.subTest(first=first):
                self.assertEqual(self.due_dates((5, first), (6, first)), [[], [first]])


class LockTest(JobTestBase):
    def test_ausloesen_waehrend_die_aufgabe_laeuft(self):
        job = self.add_job()
        inner = []
        job.side_effect = lambda log: inner.append(run_due_jobs()) or 'erledigt'
        self.trigger(6)
        job.assert_called_once()
        self.assertEqual(inner, [[]])
        self.assertEqual(JobRun.objects.get().status, JobRun.SUCCEEDED)

    def test_abgebrochener_lauf(self):
        job = self.add_job()
        with at(6):
            JobRun.objects.create(job='test', due_date=DAY, started_at=timezone.now())
        self.trigger(7)
        job.assert_not_called()
        self.assertEqual(JobRun.objects.get().status, JobRun.RUNNING)

    def test_nach_einem_fehler_erst_am_naechsten_tag(self):
        job = self.add_failing_job()
        self.trigger_failing(6)
        self.trigger(7)
        job.assert_called_once()
        self.trigger_failing(6, day=DAY + datetime.timedelta(days=1))
        self.assertEqual(job.call_count, 2)


class NeverConcurrentTest(JobTestBase):
    """Nie gleichzeitig"""
    def start(self, *args, preview=False, **kwargs):
        with at(*args, **kwargs):
            return run_job(registry.jobs['test'], preview=preview)

    def hang(self, *args, **fields):
        with at(*args):
            return JobRun.objects.create(**{'job': 'test', 'started_at': timezone.now(), **fields})

    def test_von_hand_waehrend_eines_laufs(self):
        job = self.add_job(preview=mock.Mock())
        self.hang(6, 0)
        self.assertIsNone(self.start(6, 30))
        self.assertIsNone(self.start(6, 30, preview=True))
        job.assert_not_called()
        self.assertEqual(JobRun.objects.count(), 1)

    def test_waehrend_einer_vorschau(self):
        job = self.add_job()
        self.hang(6, 0, preview=True)
        self.assertIsNone(self.start(6, 30))
        job.assert_not_called()

    def test_andere_aufgabe_laeuft_trotzdem(self):
        self.add_job()
        self.hang(6, 0, job='andere')
        self.assertEqual(self.start(6, 30).status, JobRun.SUCCEEDED)

    def test_automatischer_lauf_wird_nachgeholt(self):
        job = self.add_job()
        manual = self.hang(6, 16)
        self.assertEqual(self.trigger(6, 17), [])
        JobRun.objects.filter(pk=manual.pk).update(status=JobRun.SUCCEEDED)
        run, = self.trigger(7, 17)
        self.assertEqual(run.due_date, DAY)
        job.assert_called_once()

    def test_haengender_lauf_verhindert_den_naechsten_nicht(self):
        self.add_job()
        yesterday = DAY - datetime.timedelta(days=1)
        with at(6, day=yesterday):
            stale = JobRun.objects.create(job='test', due_date=yesterday, started_at=timezone.now(), log='06:17:01 A\n')
        run, = self.trigger(6)
        self.assertEqual(run.status, JobRun.SUCCEEDED)
        stale.refresh_from_db()
        self.assertEqual((stale.status, stale.log), (JobRun.FAILED, '06:17:01 A\n'))
        self.assertIn('Abgebrochen', stale.result)

    def test_erst_nach_einer_stunde_abgebrochen(self):
        self.add_job()
        self.hang(6, 0)
        self.assertIsNone(self.start(7, 0))
        self.assertIsNotNone(self.start(7, 1))

    def test_migration_schliesst_haengende_laeufe_ab(self):
        running, done = self.hang(6), self.hang(6, status=JobRun.SUCCEEDED, result='erledigt')
        import_module('gartenberg.migrations.0018_jobrun_log_preview_lock').close_running(apps, None)
        for run in (running, done):
            run.refresh_from_db()
        self.assertEqual((running.status, done.status, done.result), (JobRun.FAILED, JobRun.SUCCEEDED, 'erledigt'))


class RunLogTest(JobTestBase):
    """Ablauf im Protokoll"""
    def test_zeilen_mit_uhrzeit_in_reihenfolge(self):
        def job(log):
            for line in ('eins', 'zwei', 'drei'):
                log(line)
        self.add_job(side_effect=job)
        self.trigger(6)
        self.assertEqual(JobRun.objects.get().log, '06:17:00 eins\n06:17:00 zwei\n06:17:00 drei\n')

    def test_sofort_gespeichert(self):
        seen = []

        def job(log):
            log('eins')
            log('zwei')
            seen.append(JobRun.objects.values_list('status', 'log').get())
        self.add_job(side_effect=job)
        self.trigger(6)
        self.assertEqual(seen, [(JobRun.RUNNING, '06:17:00 eins\n06:17:00 zwei\n')])

    def test_fehler_unterwegs(self):
        def job(log):
            log('eins')
            log('zwei')
            raise RuntimeError('Abbruch')
        self.add_job(side_effect=job)
        self.trigger_failing(6)
        run = JobRun.objects.get()
        self.assertEqual((run.status, run.result, run.log.count('\n')), (JobRun.FAILED, 'Abbruch', 2))
        self.assertIn(reverse('admin:gartenberg_jobrun_change', args=[run.pk]), mail.outbox[0].body)

    def test_zeilen_ueberstehen_ein_rollback(self):
        def job(log):
            with transaction.atomic():
                log('eins')
                raise RuntimeError('Abbruch')
        self.add_job(side_effect=job)
        self.trigger_failing(6)
        self.assertEqual(JobRun.objects.get().log, '06:17:00 eins\n')


class LogTest(JobTestBase):
    def test_erfolgreicher_lauf(self):
        self.add_job(return_value='2 einzutragen, 3 Empfänger')
        self.trigger(6)
        run = JobRun.objects.get()
        self.assertEqual((run.job, run.due_date, run.status, run.result),
                         ('test', DAY, JobRun.SUCCEEDED, '2 einzutragen, 3 Empfänger'))
        self.assertIsNotNone(run.started_at)
        self.assertIsNotNone(run.finished_at)
        self.assertEqual(mail.outbox, [])

    def test_ohne_ergebnistext(self):
        self.add_job(return_value=None)
        self.trigger(6)
        self.assertEqual(JobRun.objects.values_list('status', 'result').get(), (JobRun.SUCCEEDED, ''))

    def test_rollback_der_aufgabe_laesst_das_protokoll_stehen(self):
        def job(log):
            with transaction.atomic():
                make_member('Franz', 'franz@e2e-test.local')
                raise RuntimeError('Abbruch')
        self.add_job(side_effect=job)
        self.trigger_failing(6)
        self.assertEqual(JobRun.objects.values_list('status', 'result').get(), (JobRun.FAILED, 'Abbruch'))

    def test_alte_eintraege_werden_geloescht(self):
        self.add_job()
        for days in (91, 89):
            self.trigger(6, day=DAY - datetime.timedelta(days=days))
        self.trigger(6)
        self.assertEqual(list(JobRun.objects.values_list('due_date', flat=True)),
                         [DAY, DAY - datetime.timedelta(days=89)])


@override_settings(CONTACTS={'general': 'info@e2e-test.local'})
class FailureTest(JobTestBase):
    def test_uebrige_aufgaben_laufen_trotzdem(self):
        self.add_failing_job('erste')
        second = self.add_job('zweite')
        self.trigger_failing(6)
        second.assert_called_once()
        self.assertEqual(dict(JobRun.objects.values_list('job', 'status')),
                         {'erste': JobRun.FAILED, 'zweite': JobRun.SUCCEEDED})

    def test_fehlermail(self):
        self.add_failing_job(reason='Depot «Aarau Telli» fehlt & <mehr>')
        logs = self.trigger_failing(6)
        self.assertIn('Traceback', logs[0])

        run = JobRun.objects.get()
        self.assertEqual((run.status, run.result), (JobRun.FAILED, 'Depot «Aarau Telli» fehlt & <mehr>'))
        self.assertIsNotNone(run.finished_at)
        message, = mail.outbox
        self.assertEqual(message.to, ['info@e2e-test.local'])
        self.assertIn('Aufgabe test', message.subject)
        self.assertIn('Aufgabe test', message.body)
        self.assertIn('30.12.2026 06:17', message.body)
        self.assertIn('Depot «Aarau Telli» fehlt & <mehr>', message.body)
        self.assertIn(reverse('admin:gartenberg_jobrun_change', args=[run.pk]), message.body)
        self.assertNotIn('Traceback', message.body)

    def test_empfaenger_der_fehlermail(self):
        """Mitglieder mit der Berechtigung statt der Kontaktadresse; ohne aktives Mitglied wieder diese."""
        permission = Permission.objects.get(codename='receive_job_failures')
        group = Group.objects.create(name='Technik')
        group.permissions.add(permission)
        anna, beat, doris = (make_member(name, f'{name.lower()}@e2e-test.local') for name in ('Anna', 'Beat', 'Doris'))
        anna.user.user_permissions.add(permission)
        beat.user.groups.add(group)
        User.objects.filter(pk=doris.user.pk).update(is_superuser=True)
        self.add_failing_job()
        self.trigger_failing(6)
        self.assertEqual(sorted(message.to for message in mail.outbox), [['anna@e2e-test.local'], ['beat@e2e-test.local']])

        mail.outbox.clear()
        User.objects.filter(pk__in=[anna.user.pk, beat.user.pk]).update(is_active=False)
        self.trigger_failing(6, day=DAY + datetime.timedelta(days=1))
        self.assertEqual([message.to for message in mail.outbox], [['info@e2e-test.local']])

    def test_ausnahme_ohne_meldung(self):
        self.add_job(side_effect=RuntimeError)
        self.trigger_failing(6)
        self.assertEqual(JobRun.objects.get().result, 'RuntimeError')

    def test_mailserver_nicht_erreichbar(self):
        self.add_failing_job()
        second = self.add_job('zweite')
        with MAIL_DOWN:
            logs = self.trigger_failing(6)
        self.assertEqual(len(logs), 2)
        run = JobRun.objects.get(job='test')
        self.assertEqual((run.status, run.result), (JobRun.FAILED, 'Depot fehlt'))
        second.assert_called_once()

        # Noch immer nicht erreichbar: ein Versuch je Auslösen, und die Aufgaben sind davon nicht betroffen
        with MAIL_DOWN:
            self.assertEqual(len(self.trigger_failing(7)), 1)
        registry.jobs.pop('test')  # auch wenn es die Aufgabe inzwischen nicht mehr gibt
        self.trigger(8)
        message, = mail.outbox
        self.assertIn('30.12.2026 06:17', message.body)
        self.assertIn('Depot fehlt', message.body)
        self.trigger(9)
        self.assertEqual(len(mail.outbox), 1)

    def test_fehlermail_von_hand_wird_nachgeholt(self):
        self.add_failing_job()
        with MAIL_DOWN, at(4), self.assertLogs('gartenberg.jobs.runner', 'ERROR'):
            run_job(registry.jobs['test'])
        self.trigger(5)
        self.assertEqual(len(mail.outbox), 1)

    def test_abgebrochener_lauf_wird_gemeldet(self):
        self.add_job()
        yesterday = DAY - datetime.timedelta(days=1)
        with at(6, day=yesterday):
            JobRun.objects.create(job='test', due_date=yesterday, started_at=timezone.now())
        self.trigger(6)
        message, = mail.outbox
        self.assertIn('29.12.2026 06:17', message.body)
        self.assertIn('Abgebrochen', message.body)


class MailToPermissionTest(TestCase):
    """Versand an Personen, denen eine Berechtigung zugewiesen ist"""
    CODENAME = 'receive_job_failures'

    def setUp(self):
        self.log = []
        self.permission = Permission.objects.get(codename=self.CODENAME)

    def member(self, name, permission=True, **user_fields):
        member = make_member(name, f'{name.lower()}@e2e-test.local')
        User.objects.filter(pk=member.user.pk).update(**{'is_active': True, **user_fields})
        if permission:
            member.user.user_permissions.add(self.permission)
        return member

    def send(self):
        return mail_to_permission(self.CODENAME, 'Test', 'juntagrico/mails/admin/base.txt', {'message': 'Hallo'},
                                  self.log.append)

    def test_empfaenger(self):
        group = Group.objects.create(name='Zuständige')
        group.permissions.add(self.permission)
        anna, beat, emil = self.member('Anna'), self.member('Beat', permission=False), self.member('Emil', is_superuser=True)
        for member in (anna, beat):
            member.user.groups.add(group)
        self.member('Doris', permission=False, is_superuser=True)
        self.member('Gina', is_active=False)
        fritz = self.member('Fritz')
        type(fritz).objects.filter(pk=fritz.pk).update(cancellation_date=DAY, deactivation_date=datetime.date(2020, 1, 1))
        self.assertEqual(self.send(), Mailing(3, 'Mail an 3 Empfänger.'))
        self.assertEqual(sorted(message.to for message in mail.outbox),
                         [[f'{name}@e2e-test.local'] for name in ('anna', 'beat', 'emil')])
        line, = self.log
        self.assertEqual(sorted(map(int, re.findall(r'\d+', line))), sorted([anna.pk, beat.pk, emil.pk]))

    def test_niemand_zugewiesen(self):
        self.member('Doris', permission=False, is_superuser=True)
        self.assertEqual(self.send(), Mailing(0, 'Keine Mail versendet: Die Berechtigung «Fehlermeldungen der Aufgaben '
                                                 'erhalten» ist niemandem zugewiesen.'))
        self.assertEqual(self.log, ['Keine Mail versendet: Empfänger fehlen.'])
        self.assertEqual(mail.outbox, [])

    def test_versandfehler_ohne_adresse(self):
        self.member('Anna')
        error = OSError('anna@e2e-test.local abgelehnt')
        with mock.patch('gartenberg.jobs.recipients.EmailBuilder.send', side_effect=error):
            with self.assertRaises(MailNotSent) as raised:
                self.send()
        self.assertEqual(str(raised.exception), 'Mail nicht versendet (OSError).')
        self.assertIs(raised.exception.__cause__, error)
        self.assertEqual(self.log, [])


class RunJobsCommandTest(JobTestBase):
    def run_jobs(self, *args, hour=5):
        out = StringIO()
        with at(hour):
            call_command('run_jobs', *args, stdout=out)
        return out.getvalue()

    def test_von_hand_vor_dem_automatischen_lauf(self):
        job, other = self.add_job(), self.add_job('andere')
        self.assertIn('test: erfolgreich – erledigt', self.run_jobs('test'))
        other.assert_not_called()
        self.trigger(6)
        self.assertEqual(job.call_count, 2)
        self.assertEqual(list(JobRun.objects.filter(job='test').values_list('due_date', flat=True)), [DAY, None])

    def test_von_hand_nach_dem_automatischen_lauf_und_mehrmals(self):
        job = self.add_job()
        self.trigger(6)
        self.run_jobs('test', hour=7)
        self.run_jobs('test', hour=7)
        self.assertEqual(job.call_count, 3)

    def test_ohne_name_nur_faellige(self):
        early, late = self.add_job('frueh', hour=5), self.add_job('spaet', hour=6)
        self.assertIn('frueh', self.run_jobs())
        self.assertEqual(self.run_jobs(), '')
        early.assert_called_once()
        late.assert_not_called()

    def test_unbekannte_aufgabe(self):
        self.add_job('eins')
        self.add_job('zwei')
        with self.assertRaisesMessage(CommandError, 'eins, zwei'):
            self.run_jobs('drei')
        self.assertFalse(JobRun.objects.exists())

    def test_aufgabe_laeuft_bereits(self):
        job = self.add_job()
        with at(5):
            JobRun.objects.create(job='test', started_at=timezone.now())
        with self.assertRaisesMessage(CommandError, 'läuft bereits'):
            self.run_jobs('test')
        job.assert_not_called()

    def test_zeigt_den_ablauf(self):
        self.add_job(side_effect=lambda log: log('eine Zeile'))
        self.assertIn('05:17:00 eine Zeile\n', self.run_jobs('test'))

    def test_vorschau_ersetzt_den_automatischen_lauf_nicht(self):
        preview = mock.Mock(return_value='0 Änderungen')
        job = self.add_job(preview=preview)
        self.assertIn('0 Änderungen', self.run_jobs('test', '--preview'))
        job.assert_not_called()
        self.trigger(6)
        job.assert_called_once()
        preview.assert_called_once()
        self.assertEqual(list(JobRun.objects.values_list('preview', 'due_date')), [(False, DAY), (True, None)])

    def test_ohne_angebotene_vorschau(self):
        self.add_job()
        for args, message in ((['test', '--preview'], 'keine Vorschau'), (['--preview'], 'Namen einer Aufgabe')):
            with self.subTest(args=args), self.assertRaisesMessage(CommandError, message):
                self.run_jobs(*args)
        self.assertFalse(JobRun.objects.exists())

    def test_fehlermail_der_vorschau(self):
        self.add_job(preview=mock.Mock(side_effect=RuntimeError('Abbruch')))
        with self.assertLogs('gartenberg.jobs.runner', 'ERROR'), self.assertRaises(CommandError):
            self.run_jobs('test', '--preview')
        self.assertIn('Vorschau der Aufgabe «Aufgabe test»', mail.outbox[0].subject)

    def test_angelegten_lauf_ausfuehren(self):
        preview = mock.Mock(return_value='nichts')
        job = self.add_job(preview=preview)
        with at(5):
            run = JobRun.objects.create(job='test', started_at=timezone.now(), preview=True, log='05:17:00 Gestartet\n')
        self.run_jobs('--run', str(run.pk))
        run.refresh_from_db()
        self.assertEqual((run.status, run.result, run.log), (JobRun.SUCCEEDED, 'nichts', '05:17:00 Gestartet\n'))
        job.assert_not_called()
        for args in (['--run', str(run.pk)], ['--run', '0'], ['test', '--run', str(run.pk)]):
            with self.subTest(args=args), self.assertRaises(CommandError):
                self.run_jobs(*args)
        preview.assert_called_once()

    def test_fehler_ergibt_fehlercode(self):
        self.add_failing_job()
        with self.assertLogs('gartenberg.jobs.runner', 'ERROR'), self.assertRaises(CommandError):
            self.run_jobs('test')
        self.assertEqual(JobRun.objects.get().status, JobRun.FAILED)
        self.assertEqual(len(mail.outbox), 1)


class RemindMembersTest(Fixtures, JobTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.set_up_data()
        AreaCoordinator.objects.create(area=cls.area, member=cls.member2)  # Organisator im Kalendereintrag
        cls.tomorrow = RecuringJob.objects.create(
            type=cls.job_type, slots=4,
            time=datetime.datetime.combine(DAY + datetime.timedelta(days=1), datetime.time(6, 17), ZURICH))
        Assignment.objects.create(job=cls.tomorrow, member=cls.member, amount=1)

    def remind(self):
        with at(6), mock.patch('builtins.print'):  # juntagrico meldet jede Erinnerung mit print
            call_command('remind_members', '--skip-checks')

    def test_django_nimmt_das_eigene_kommando(self):
        self.assertEqual(get_commands()['remind_members'], 'gartenberg')

    def test_erinnert_und_fuehrt_aufgaben_aus(self):
        job = self.add_job()
        self.remind()
        self.remind()
        job.assert_called_once()
        self.assertEqual([message.to for message in mail.outbox], [[self.member.email]])

    def test_aufgabe_schlaegt_fehl(self):
        self.add_failing_job()
        with self.assertLogs('gartenberg.jobs.runner', 'ERROR'):
            self.remind()
        self.assertIn([self.member.email], [message.to for message in mail.outbox])
        self.tomorrow.refresh_from_db()
        self.assertTrue(self.tomorrow.reminder_sent)

    def test_erinnern_schlaegt_fehl(self):
        job = self.add_job()
        with mock.patch('juntagrico.mailer.membernotification.job_reminder', side_effect=OSError('Mailserver')):
            with self.assertRaisesMessage(OSError, 'Mailserver'):
                self.remind()
        job.assert_called_once()
        self.assertEqual(JobRun.objects.get().status, JobRun.SUCCEEDED)


@override_settings(STORAGES=STORAGES)
class AdminTest(JobTestBase):
    def setUp(self):
        super().setUp()
        self.add_job()
        with at(5):
            call_command('run_jobs', 'test', stdout=StringIO())
        self.trigger(6)
        self.automatic, self.manual = JobRun.objects.all()
        self.list_url = reverse('admin:gartenberg_jobrun_changelist')
        self.detail_url = reverse('admin:gartenberg_jobrun_change', args=[self.automatic.pk])

    def login(self, permission=False, **flags):
        user = make_member('Karin', 'karin@e2e-test.local').user
        for name, value in {'is_staff': True, **flags}.items():
            setattr(user, name, value)
        user.save()
        if permission:
            user.user_permissions.add(Permission.objects.get(codename='view_jobrun'))
        self.client.force_login(user)

    def test_einsicht_mit_berechtigung(self):
        self.login(permission=True)
        response = self.client.get(self.list_url)
        self.assertContains(response, 'erledigt', count=2)
        self.assertContains(response, 'von Hand', count=1)
        self.assertContains(self.client.get(self.detail_url), '30. Dezember 2026')
        manual_url = reverse('admin:gartenberg_jobrun_change', args=[self.manual.pk])
        self.assertContains(self.client.get(manual_url), 'von Hand')

    def test_stunde_nur_bei_stuendlichen_aufgaben(self):
        self.add_job('stuendlich', register=hourly_job)
        self.trigger(0, day=DAY + datetime.timedelta(days=1))
        self.login(permission=True)
        response = self.client.get(self.list_url)
        self.assertContains(response, '31. Dezember 2026, 0 Uhr')
        self.assertContains(response, '30. Dezember 2026</td>')

    def test_keine_einsicht_ohne_berechtigung(self):
        self.login()
        for url in (self.list_url, self.detail_url):
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_nicht_aenderbar_auch_fuer_superuser(self):
        self.login(is_superuser=True)
        self.assertEqual(self.client.get(self.detail_url).status_code, 200)
        delete_url = reverse('admin:gartenberg_jobrun_delete', args=[self.automatic.pk])
        for url in (self.detail_url, delete_url, reverse('admin:gartenberg_jobrun_add')):
            self.assertEqual(self.client.post(url, {'result': 'anders', 'post': 'yes'}).status_code, 403)
        self.automatic.refresh_from_db()
        self.assertEqual(self.automatic.result, 'erledigt')

    def test_ablauf_nur_beim_einzelnen_lauf(self):
        self.login(permission=True)
        JobRun.objects.filter(pk=self.automatic.pk).update(log='06:17:01 Zeile A\n06:17:02 Zeile B\n')
        self.assertContains(self.client.get(self.detail_url), '06:17:01 Zeile A<br>06:17:02 Zeile B')
        self.assertNotContains(self.client.get(self.list_url), 'Zeile A')
        self.assertEqual(self.client.post(self.detail_url, {'log': 'anders'}).status_code, 403)

    def test_vorschau_ist_erkennbar(self):
        self.login(permission=True)
        JobRun.objects.filter(pk=self.manual.pk).update(preview=True)
        self.assertContains(self.client.get(self.list_url), 'Vorschau')

    def test_frueherer_lauf_ohne_ablauf(self):
        self.login(permission=True)
        self.assertEqual(self.automatic.log, '')
        self.assertContains(self.client.get(self.detail_url), 'Ablauf')


@override_settings(STORAGES=STORAGES)
class StartTest(JobTestBase):
    """Start in der Datenverwaltung"""
    def setUp(self):
        super().setUp()
        self.job = self.add_job()
        # Mit Signatur wie echte Aufgaben: Ein Template, das sie aufruft statt nachzusehen, fiele sonst nicht auf
        self.preview = mock.create_autospec(lambda log: None)
        self.add_job('mit-vorschau', preview=self.preview)
        self.real_popen = subprocess.Popen
        patcher = mock.patch('gartenberg.jobs.runner.subprocess.Popen')
        self.popen = patcher.start()
        self.addCleanup(patcher.stop)
        self.list_url = reverse('admin:gartenberg_jobrun_changelist')
        self.start_url = reverse('admin:gartenberg_jobrun_start')

    def login(self, *permissions):
        self.member = make_member('Karin', 'karin@e2e-test.local')
        user = self.member.user
        user.is_staff = True
        user.save()
        user.user_permissions.set(Permission.objects.filter(codename__in=permissions))
        self.client.force_login(user)

    def start(self, job='test', **data):
        return self.client.post(self.start_url, {'job': job, **data})

    def test_start_kehrt_sofort_zurueck(self):
        self.login('view_jobrun', 'run_jobs')
        response = self.start()
        run = JobRun.objects.get()
        detail_url = reverse('admin:gartenberg_jobrun_change', args=[run.pk])
        self.assertRedirects(response, detail_url)
        self.assertEqual((run.status, run.due_date, run.preview), (JobRun.RUNNING, None, False))
        self.assertRegex(run.log, rf'^\d\d:\d\d:\d\d Gestartet von Mitglied {self.member.pk}\n$')
        self.job.assert_not_called()
        (command,), options = self.popen.call_args
        self.assertEqual(command[0], sys.executable)
        self.assertEqual(command[2:], ['run_jobs', '--run', str(run.pk)])
        self.assertTrue(options['start_new_session'])

        call_command(*command[2:], stdout=StringIO())
        self.assertContains(self.client.get(detail_url), 'erledigt')

    def test_benutzerkonto_ohne_mitglied(self):
        # Direkt statt über die Seite: juntagrico lässt solche Konten sich nicht anmelden
        user = User.objects.create_superuser('root', 'root@e2e-test.local', 'x')
        run = start_in_background(registry.jobs['test'], user)
        self.assertIn(f'Gestartet von Benutzerkonto {user.pk}', run.log)

    def test_vorschau(self):
        self.login('view_jobrun', 'run_jobs')
        self.start('mit-vorschau', preview='1')
        self.assertTrue(JobRun.objects.get().preview)

    def test_knoepfe(self):
        self.login('view_jobrun', 'run_jobs')
        rows = re.findall(r'<tr data-job="(.*?)">(.*?)</tr>', self.client.get(self.list_url).content.decode(), re.S)
        self.assertEqual([(name, html.count('Jetzt ausführen'), html.count('Vorschau')) for name, html in rows],
                         [('test', 1, 0), ('mit-vorschau', 1, 1)])
        self.preview.assert_not_called()

    def test_nur_ansehen(self):
        self.login('view_jobrun')
        self.assertNotContains(self.client.get(self.list_url), 'Jetzt ausführen')
        self.assertEqual(self.start().status_code, 403)
        self.popen.assert_not_called()
        self.assertFalse(JobRun.objects.exists())

    def test_nur_per_post_und_nur_vorhandenes(self):
        self.login('view_jobrun', 'run_jobs')
        self.assertEqual(self.client.get(self.start_url).status_code, 405)
        self.assertEqual(self.start('fehlt').status_code, 404)
        self.assertEqual(self.start(preview='1').status_code, 404)
        self.assertFalse(JobRun.objects.exists())

    def test_doppelt_geklickt(self):
        self.login('view_jobrun', 'run_jobs')
        self.start()
        response = self.client.post(self.start_url, {'job': 'test'}, follow=True)
        self.assertContains(response, 'läuft bereits')
        self.assertEqual(JobRun.objects.count(), 1)
        self.popen.assert_called_once()

    def test_prozessstart_scheitert(self):
        self.login('view_jobrun', 'run_jobs')
        self.popen.side_effect = OSError(12, 'Cannot allocate memory')
        with self.assertLogs('gartenberg.jobs.runner', 'ERROR'):
            self.start()
        run = JobRun.objects.get()
        self.assertEqual(run.status, JobRun.FAILED)
        self.assertIn('Cannot allocate memory', run.result)

    def test_kommando_laesst_sich_ausfuehren(self):
        """Der Aufruf selbst, ohne Datenbank: Pfad und Argumente stimmen."""
        self.login('view_jobrun', 'run_jobs')
        self.start()
        (command,), _ = self.popen.call_args
        with mock.patch('gartenberg.jobs.runner.subprocess.Popen', self.real_popen):
            result = subprocess.run([*command[:3], '--help'], capture_output=True, text=True)
        self.assertIn('--run', result.stdout)
