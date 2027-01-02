"""Meldung des fehlenden Geschäftsjahrs (openspec: business-year-report)."""
import datetime
import re
from urllib.parse import urlsplit

from django.test import override_settings
from juntagrico_billing.models.bill import BusinessYear

from gartenberg.jobs.runner import run_due_jobs
from gartenberg.tests.reports_base import ReportTestBase
from gartenberg.tests.test_jobs import at

MONDAY = datetime.date(2027, 1, 4)


class MissingBusinessYearTest(ReportTestBase):
    JOB, PERMISSION = 'missing-business-year', 'receive_missing_business_year'

    @staticmethod
    def year(year, **fields):
        return BusinessYear.objects.create(**{
            'name': str(year), 'start_date': datetime.date(year, 1, 1), 'end_date': datetime.date(year, 12, 31), **fields})

    def report_on(self, day):
        with at(6, day=day):
            return self.run_report()

    def assertReported(self, day, reported=True):
        self.assertEqual(len(self.report_on(day)[1]), int(reported))

    def test_neues_jahr_nicht_angelegt(self):
        self.year(2026)
        self.assign(self.anna, self.PERMISSION)
        self.superuser()
        run, messages = self.report_on(MONDAY)
        self.assertCountEqual(
            [message.to for message in messages], [[self.rita.email], [self.anna.email]])
        self.assertEqual(run.result, 'Das Geschäftsjahr ab 01.01.2027 fehlt. Mail an 2 Empfänger.')
        self.assertIn('Geschäftsjahr ab 01.01.2027 fehlt\n', run.log)

    def test_letzter_und_erster_tag(self):
        self.year(2026)
        for day, reported in ((datetime.date(2026, 1, 1), False), (datetime.date(2026, 12, 31), False),
                              (datetime.date(2027, 1, 1), True)):
            with self.subTest(day=day):
                self.assertReported(day, reported)

    def test_nur_das_kommende_jahr(self):
        self.year(2028)
        self.assertReported(MONDAY)

    def test_noch_gar_kein_geschaeftsjahr(self):
        self.assertReported(MONDAY)

    def test_bis_zum_anlegen(self):
        """Über den automatischen Lauf, montags."""
        results = []
        for week in range(3):
            if week == 2:
                self.year(2027, name=None)
            with at(6, day=MONDAY + datetime.timedelta(weeks=week)):
                results += [run.result for run in run_due_jobs() if run.job == self.JOB]
        missing = 'Das Geschäftsjahr ab 01.01.2027 fehlt. Mail an 1 Empfänger.'
        self.assertEqual(
            results, [missing, missing, 'Keine Meldung nötig, das laufende Geschäftsjahr ist angelegt.'])

    def test_zeitraum_und_link(self):
        _, (message,) = self.report_on(MONDAY)
        self.assertIn('Geschäftsjahr nicht angelegt', message.subject)
        self.assertIn('vom 01.01.2027 bis 31.12.2027 ist', message.body)
        link, = re.findall(r'https?://\S+/businessyear/\S+', message.body)
        self.client.force_login(self.superuser())
        response = self.client.get(urlsplit(link).path)
        self.assertContains(response, 'name="start_date"')

    @override_settings(BUSINESS_YEAR_START={'day': 1, 'month': 7})
    def test_abweichender_jahresbeginn(self):
        _, (message,) = self.report_on(MONDAY)
        self.assertIn('vom 01.07.2026 bis 30.06.2027 ist', message.body)
