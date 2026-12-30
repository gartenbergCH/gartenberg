"""Meldungen zu Arbeitseinsätzen (openspec: assignment-reports)."""
import datetime
from unittest import mock

from django.contrib.admin.models import ADDITION, CHANGE, LogEntry
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from juntagrico.entity.jobs import Assignment, JobType
from juntagrico.entity.member import Member

from gartenberg.models import FirstSignupNotice, JobRun
from gartenberg.reports.assignments import creation_entries, unpinned_jobs
from gartenberg.tests.reports_base import ReportTestBase
from gartenberg.tests.test_jobs import at


class FirstSignupsTest(ReportTestBase):
    """Meldung von Ersteinschreibungen, nur einmal melden"""
    JOB, PERMISSION = 'first-signups', 'receive_first_signups'

    def sign_up(self, days, member=None, **job):
        return self.assignment(self.days(days), member=member, **job)

    def test_erste_einschreibung(self):
        self.sign_up(20)
        first = self.sign_up(12)
        run, (message,) = self.run_report()
        self.assertIn('Neue Ersteinschreibungen (1)', message.subject)
        self.assertIn('Dieses Mitglied hat sich', message.body)
        self.assertIn(f'- Anna Test, anna@e2e-test.local\n  {self.days(12):%d.%m.%Y} 09:00, Jäten\n', message.body)
        self.assertRegex(message.body, rf'https?://\S+/my/jobs/{first.job_id}/\n')
        self.assertEqual(message.body.count('Anna Test'), 1)

    def test_nach_einsatzzeitpunkt_geordnet(self):
        beat = self.member('Beat')
        self.sign_up(9)
        Assignment.objects.create(job=self.one_time_job(self.days(3), displayed_name='Fest'), member=beat, amount=1)
        body = self.body()
        self.assertIn('Diese 2 Mitglieder haben', body)
        self.assertIn(', Fest\n', body)
        self.assertLess(body.index('Beat Test'), body.index('Anna Test'))

    def test_schon_einmal_dabei(self):
        self.sign_up(-300)
        self.sign_up(5)
        self.assertSilent()

    def test_frueherer_einsatz_abgesagt(self):
        self.sign_up(-300, canceled=True)
        self.sign_up(5)
        self.assertIn('Anna Test', self.body())

    def test_kuenftiger_einsatz_abgesagt(self):
        self.sign_up(5, canceled=True)
        self.assertSilent()

    def test_niemand_neu(self):
        self.assertSilent()

    def test_am_naechsten_tag(self):
        self.sign_up(5)
        self.body()
        self.assertSilent()
        self.sign_up(6, member=self.member('Beat'))
        self.assertNotIn('Anna', self.body())

    def test_umgemeldet(self):
        assignment = self.sign_up(5)
        self.body()
        assignment.delete()
        self.sign_up(8)
        self.assertSilent()

    def test_versand_gescheitert(self):
        self.sign_up(5)
        with (mock.patch('gartenberg.jobs.recipients.EmailBuilder.send', side_effect=OSError),
              self.assertLogs('gartenberg.jobs.runner', 'ERROR')):
            self.run_report(status=JobRun.FAILED)
        self.assertFalse(FirstSignupNotice.objects.exists())
        self.assertIn('Anna Test', self.body())

    def test_zuweisung_erst_spaeter(self):
        self.sign_up(5)
        self.rita.user.user_permissions.clear()
        run, messages = self.run_report()
        self.assertEqual(messages, [])
        self.assertIn('niemandem zugewiesen', run.result)
        self.assign(self.rita, self.PERMISSION)
        self.assertIn('Anna Test', self.body())

    def test_protokoll(self):
        self.assign(self.member('Dora'), self.PERMISSION)
        self.assign(self.member('Emil'), self.PERMISSION)
        assignments = [self.sign_up(3), self.sign_up(4, member=self.member('Beat'))]
        run, _ = self.run_report()
        self.assertEqual(run.result, 'Ersteinschreibungen: 2. Mail an 3 Empfänger.')
        self.assertEqual([line[9:] for line in run.log.splitlines()][:2],
                         [f'Ersteinschreibung: Mitglied {a.member_id}, Einsatz {a.job_id}' for a in assignments])

    def test_gemeldetes_mitglied_in_der_datenverwaltung_loeschen(self):
        """Der Vermerk verlangt dafür kein zusätzliches Recht."""
        FirstSignupNotice.objects.create(member=self.anna, notified_at=self.at_time(self.today))
        self.client.force_login(self.staff('Dora', 'view_member', 'delete_member', 'delete_user'))
        self.client.post(reverse('admin:juntagrico_member_delete', args=[self.anna.pk]), {'post': 'yes'})
        self.assertFalse(Member.objects.filter(pk=self.anna.pk).exists())
        self.assertFalse(FirstSignupNotice.objects.exists())


class UnpinnedJobsTest(ReportTestBase):
    """Meldung nicht gepinnter Einsätze, Angaben je Einsatz"""
    JOB, PERMISSION = 'unpinned-jobs', 'receive_unpinned_jobs'

    @staticmethod
    def log_entry(job, user, when, action=ADDITION):
        entry = LogEntry.objects.create(
            user=user, content_type=ContentType.objects.get_for_model(job), object_id=str(job.pk), object_repr='',
            action_flag=action)
        LogEntry.objects.filter(pk=entry.pk).update(action_time=when)

    def test_einmaliger_und_wiederkehrender_einsatz(self):
        one_time, recuring = self.one_time_job(self.days(9)), self.job(self.days(3), taken=1)
        run, (message,) = self.run_report()
        self.assertIn('Nicht gepinnte Einsätze (2)', message.subject)
        self.assertIn('Diese 2 künftigen Einsätze haben', message.body)
        self.assertIn('bei den Einsätzen «Pinned»', message.body)
        self.assertIn(f'- {self.days(3):%d.%m.%Y} 09:00, Jäten: 3 freie Plätze\n', message.body)
        self.assertIn(f'- {self.days(9):%d.%m.%Y} 09:00, Hoffest: 4 freie Plätze\n', message.body)
        self.assertRegex(message.body, rf'https?://\S+/admin/juntagrico/recuringjob/{recuring.pk}/change/\n')
        self.assertRegex(message.body, rf'https?://\S+/admin/juntagrico/onetimejob/{one_time.pk}/change/\n')
        self.assertLess(message.body.index('Jäten'), message.body.index('Hoffest'))
        self.assertEqual(run.result, 'Nicht gepinnte Einsätze: 2. Mail an 1 Empfänger.')
        self.assertEqual([line[9:] for line in run.log.splitlines()][:2],
                         [f'Nicht gepinnt: Einsatz {job.pk}' for job in (recuring, one_time)])

    def test_pinnen_bewirkt_nichts_mehr(self):
        self.job(self.days(-1))
        self.job(self.days(3), canceled=True)
        self.job(self.days(3), slots=2, taken=2)
        self.assertSilent()

    def test_ein_freier_platz(self):
        self.job(self.days(3), slots=2, taken=1)
        body = self.body()
        self.assertIn('Dieser künftige Einsatz hat', body)
        self.assertIn(': 1 freier Platz\n', body)
        self.assertIn('beim Einsatz «Pinned»', body)

    def test_unbegrenzte_plaetze(self):
        self.job(self.days(3), slots=0, infinite_slots=True, taken=1)
        self.assertIn(': unbegrenzt freie Plätze\n', self.body())

    def test_selbstaendiger_einsatz(self):
        self.job(self.days(3), job_type=self.type('Selbständig', visible=False), slots=2)
        self.assertSilent()

    def test_bis_zum_pinnen(self):
        job = self.job(self.days(3))
        self.body()
        self.body()
        job.pinned = True
        job.save()
        self.assertSilent()

    def test_erfasst_in_der_datenverwaltung(self):
        job = self.job(self.days(3))
        dora, emil = self.user('Dora'), self.user('Emil')
        self.log_entry(job, emil, self.at_time(datetime.date(2026, 2, 7)), CHANGE)
        self.log_entry(job, dora, self.at_time(datetime.date(2026, 2, 5), 14, 10))
        body = self.body()
        self.assertIn('  Erfasst am 05.02.2026 14:10 von Dora Test\n', body)
        self.assertNotIn('Emil', body)

    def test_erfasst_von_konto_ohne_mitglied(self):
        self.log_entry(self.one_time_job(self.days(3)), User.objects.create_user('technik'), self.at_time(self.today))
        self.assertIn(' von technik\n', self.body())

    def test_kein_protokolleintrag(self):
        job = self.job(self.days(3))
        self.log_entry(job, self.user('Emil'), self.at_time(self.today), CHANGE)
        self.assertIn('  Erfasst unbekannt\n', self.body())

    def test_anzahl_abfragen_unabhaengig_von_den_einsaetzen(self):
        user = self.user('Dora')
        for count in (2, 10):
            while len(jobs := list(unpinned_jobs())) < count:
                self.log_entry(self.job(self.days(3)), user, self.at_time(self.today))
            creation_entries(jobs)  # füllt den Zwischenspeicher der Inhaltstypen
            with self.subTest(count=count), self.assertNumQueries(1):
                entries = creation_entries(jobs)
                self.assertEqual({entry.user.member.first_name for entry in entries.values()}, {'Dora'})
            self.assertEqual(len(entries), count)


class DistributionStaffingTest(ReportTestBase):
    """Besetzung der Ernteverteilung, Angaben, festgelegte Jobarten"""
    JOB, PERMISSION = 'distribution-staffing', 'receive_distribution_staffing'
    FIRST = datetime.date(2026, 12, 1)
    JANUARY = datetime.date(2027, 1, 7)

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.packing, cls.lead, cls.tour = cls.distribution_types()

    def run_report(self, name=None, status=JobRun.SUCCEEDED, day=FIRST):
        with at(6, day=day):
            return super().run_report(name, status)

    def test_folgemonat_ueber_den_jahreswechsel(self):
        for date, hour, minute in ((datetime.date(2026, 12, 31), 23, 59), (datetime.date(2027, 1, 1), 0, 0),
                                   (datetime.date(2027, 1, 31), 23, 30), (datetime.date(2027, 2, 1), 0, 0)):
            self.job(date, hour, minute, job_type=self.tour)
        for day in (self.FIRST, datetime.date(2026, 12, 15), datetime.date(2026, 12, 31)):
            with self.subTest(day=day):
                _, (message,) = self.run_report(day=day)
                self.assertIn('Besetzung der Ernteverteilung Januar 2027', message.subject)
                self.assertIn('Im Januar 2027 sind 2 von 2 Einsätzen', message.body)
                self.assertIn('Freitag, 01.01.2027\n', message.body)
                self.assertIn('Sonntag, 31.01.2027\n', message.body)

    def test_andere_einsaetze(self):
        self.job(self.JANUARY)
        self.job(self.JANUARY, job_type=self.type('Vorabpacken/Bündeln'))
        self.job(self.JANUARY, job_type=self.tour, canceled=True)
        self.assertSilent()

    def test_unterbesetzt_und_besetzt(self):
        packing = self.job(self.JANUARY, 8, job_type=self.packing, slots=6, taken=4)
        tour = self.job(self.JANUARY, 10, job_type=self.tour, slots=2, taken=2)
        later = self.job(self.JANUARY + datetime.timedelta(days=7), job_type=self.lead, slots=1, taken=1)
        run, (message,) = self.run_report()
        self.assertRegex(message.body, (
            r'Im Januar 2027 sind 1 von 3 Einsätzen der Ernteverteilung unterbesetzt\.\n\n'
            r'Donnerstag, 07\.01\.2027\n'
            r'- Abpacken: 4 von 6 Plätzen belegt, UNTERBESETZT, 2 frei\n'
            rf'  https?://\S+/my/jobs/{packing.pk}/\n'
            r'- Verteilfahrt: 2 von 2 Plätzen belegt\n'
            rf'  https?://\S+/my/jobs/{tour.pk}/\n\n'
            r'Donnerstag, 14\.01\.2027\n'
            r'- Leitung Abpacken: 1 von 1 Plätzen belegt\n'))
        self.assertEqual(run.result, 'Einsätze der Ernteverteilung im Januar 2027: 3, davon unterbesetzt: 1. '
                                     'Mail an 1 Empfänger.')
        self.assertEqual([line[9:] for line in run.log.splitlines()][:3], [
            f'Einsatz {packing.pk}: unterbesetzt, 2 frei', f'Einsatz {tour.pk}: besetzt', f'Einsatz {later.pk}: besetzt'])

    def test_link_ohne_verwaltungsrechte(self):
        job = self.job(self.JANUARY, job_type=self.tour)
        self.client.force_login(self.anna.user)
        self.assertEqual(self.client.get(reverse('job', args=[job.pk])).status_code, 200)

    def test_alles_besetzt(self):
        self.job(self.JANUARY, job_type=self.tour, slots=1, taken=1)
        self.assertIn('ist der einzige Einsatz der Ernteverteilung besetzt.', self.body())
        self.job(self.JANUARY, job_type=self.packing, slots=0, infinite_slots=True, taken=1)
        body = self.body()
        self.assertIn('sind alle 2 Einsätze der Ernteverteilung besetzt.', body)
        self.assertIn('- Abpacken: 1 von unbegrenzt vielen Plätzen belegt\n', body)
        self.assertNotIn('UNTERBESETZT', body)

    def test_jobart_umbenannt(self):
        self.job(self.JANUARY, job_type=self.packing)
        JobType.objects.filter(pk=self.tour.pk).update(name='ARCHIV Verteilfahrt')
        with self.assertLogs('gartenberg.jobs.runner', 'ERROR'):
            run, (failure,) = self.run_report(status=JobRun.FAILED)
        self.assertIn('«Verteilfahrt»', run.result)
        self.assertNotIn('«Abpacken»', run.result)
        self.assertIn('fehlgeschlagen', failure.subject)
