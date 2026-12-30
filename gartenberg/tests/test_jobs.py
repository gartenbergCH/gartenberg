"""Wiederkehrende Aufgaben (openspec: scheduled-jobs)."""
import datetime
from io import StringIO
from unittest import mock
from zoneinfo import ZoneInfo

from django.contrib.auth.models import Permission
from django.core import mail
from django.core.management import call_command, get_commands
from django.core.management.base import CommandError
from django.db import transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from juntagrico.entity.jobs import AreaCoordinator, Assignment, RecuringJob

from gartenberg.jobs import registry
from gartenberg.jobs.registry import daily_job
from gartenberg.jobs.runner import run_due_jobs
from gartenberg.models import JobRun
from gartenberg.tests.test_assignment_amount import STORAGES, Fixtures, make_member

ZURICH = ZoneInfo('Europe/Zurich')
DAY = datetime.date(2026, 12, 30)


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

    def add_job(self, name='test', hour=6, **kwargs):
        """Registriert eine Aufgabe; `kwargs` wie bei `Mock`, etwa `side_effect` für einen Fehler."""
        func = mock.Mock(**{'return_value': 'erledigt', **kwargs})
        daily_job(name, f'Aufgabe {name}', hour)(func)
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


class LockTest(JobTestBase):
    def test_ausloesen_waehrend_die_aufgabe_laeuft(self):
        job = self.add_job()
        inner = []
        job.side_effect = lambda: inner.append(run_due_jobs()) or 'erledigt'
        self.trigger(6)
        job.assert_called_once()
        self.assertEqual(inner, [[]])
        self.assertEqual(JobRun.objects.get().status, JobRun.SUCCEEDED)

    def test_abgebrochener_lauf(self):
        job = self.add_job()
        with at(6):
            JobRun.objects.create(job='test', due_date=DAY, started_at=datetime.datetime.now(datetime.UTC))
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
        def job():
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

    def test_ausnahme_ohne_meldung(self):
        self.add_job(side_effect=RuntimeError)
        self.trigger_failing(6)
        self.assertEqual(JobRun.objects.get().result, 'RuntimeError')

    def test_mailserver_nicht_erreichbar(self):
        self.add_failing_job()
        second = self.add_job('zweite')
        with mock.patch('django.core.mail.backends.locmem.EmailBackend.send_messages', side_effect=OSError('Mail')):
            logs = self.trigger_failing(6)
        self.assertEqual(len(logs), 2)
        run = JobRun.objects.get(job='test')
        self.assertEqual((run.status, run.result), (JobRun.FAILED, 'Depot fehlt'))
        second.assert_called_once()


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
