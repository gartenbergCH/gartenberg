import datetime
import re
from unittest import mock

from django.contrib.auth.models import Permission
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from juntagrico.entity.jobs import ActivityArea, Assignment, JobType, RecuringJob
from juntagrico.entity.location import Location
from juntagrico.entity.member import Member

from gartenberg.year_comparison import compare_years

URL = '/manage/assignments/year-comparison'
TODAY = datetime.date(2026, 6, 15)


@override_settings(STORAGES={
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class YearComparisonTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.job_type = JobType.objects.create(
            name='Jäten', activityarea=ActivityArea.objects.create(name='Anbau'), default_duration=2,
            location=Location.objects.create(name='Hof'),
        )
        cls.anna = cls.member('Anna')

    @staticmethod
    def member(first_name):
        return Member.objects.create(
            first_name=first_name, last_name='Muster', email=f'{first_name.lower()}@e2e-test.local',
            addr_street='Weg 1', addr_zipcode='5000', addr_location='Aarau', phone='079 111 11 11', confirmed=True,
        )

    def job(self, year, month, day=10, slots=4, amounts=(), hour=9, minute=0, **kwargs):
        """Einsatz zu einer Schweizer Zeit mit einer Zuweisung je Wert."""
        time = timezone.make_aware(datetime.datetime(year, month, day, hour, minute))
        job = RecuringJob.objects.create(type=self.job_type, slots=slots, time=time, **kwargs)
        for amount in amounts:
            Assignment.objects.create(job=job, member=self.anna, amount=amount)
        return job


class CompareYearsTest(YearComparisonTestCase):
    def month(self, year, month):
        figures = compare_years(year)[0].months[month - 1]
        return figures.slots, figures.amount

    def test_slots_are_not_multiplied_by_assignments(self):
        self.job(2025, 1, slots=5, amounts=(2, 1.5))
        self.job(2025, 1, day=20, slots=3, amounts=(1,))
        self.assertEqual(self.month(2025, 1), (8, 4.5))

    def test_canceled_jobs_do_not_count(self):
        self.job(2025, 1, slots=5, amounts=(1,))
        self.job(2025, 1, slots=9, amounts=(8,), canceled=True)
        self.job(2025, 2, slots=9, amounts=(8,), canceled=True)
        self.assertEqual(self.month(2025, 1), (5, 1))
        self.assertEqual(self.month(2025, 2), (None, None))

    def test_job_without_assignment(self):
        self.job(2025, 3, slots=4)
        self.assertEqual(self.month(2025, 3), (4, 0))

    def test_infinite_slots_count_as_recorded(self):
        self.job(2025, 3, slots=0, infinite_slots=True, amounts=(1, 1))
        self.assertEqual(self.month(2025, 3), (0, 2))

    def test_month_and_year_in_swiss_time(self):
        self.job(2026, 1, day=1, hour=0, minute=30, slots=7, amounts=(1,))  # in UTC noch 2025
        self.job(2026, 8, day=1, hour=0, minute=30, slots=2, amounts=(0.5,))  # Sommerzeit, in UTC noch Juli
        self.assertEqual(self.month(2025, 12), (None, None))
        self.assertEqual(self.month(2026, 1), (7, 1))
        self.assertEqual(self.month(2026, 7), (None, None))
        self.assertEqual(self.month(2026, 8), (2, 0.5))

    def test_running_total(self):
        self.job(2025, 1, slots=10, amounts=(1, 1))
        self.job(2025, 2, slots=8, amounts=(0.5,))
        self.job(2025, 12, slots=4, amounts=(1,))
        figures = compare_years(2025)[0]
        self.assertEqual([m.slots for m in figures.months], [10, 8, *[None] * 9, 4])
        self.assertEqual([m.running_slots for m in figures.months], [10, *[18] * 10, 22])
        self.assertEqual([m.running_amount for m in figures.months], [2, *[2.5] * 10, 3.5])
        self.assertEqual((figures.total_slots, figures.total_amount), (22, 3.5))

    def test_years_are_independent_and_in_given_order(self):
        self.job(2024, 6, slots=20, amounts=(1,))
        self.job(2025, 6, slots=5)
        figures = compare_years(2025, 2024)
        self.assertEqual([(f.year, f.total_slots, f.total_amount) for f in figures], [(2025, 5, 0), (2024, 20, 1)])

    def test_same_year_twice(self):
        self.job(2025, 6, slots=5)
        self.assertEqual([f.total_slots for f in compare_years(2025, 2025)], [5, 5])


class YearComparisonViewTest(YearComparisonTestCase):
    def setUp(self):
        patcher = mock.patch('gartenberg.year_comparison.timezone.localdate', return_value=TODAY)
        patcher.start()
        self.addCleanup(patcher.stop)

    def user_with(self, *codenames):
        user = self.member('Lea').user
        user.user_permissions.set(Permission.objects.filter(codename__in=codenames))
        return user

    def page(self, query='', user=None):
        self.client.force_login(user or self.user_with('view_assignment'))
        return self.client.get(URL + query)

    def compared(self, response):
        return [f.year for f in response.context['figures']]

    @staticmethod
    def table(response):
        """Texte aller Zellen je Zeile."""
        table = re.search(r'<table.*?id="year-comparison-table".*?</table>', response.content.decode(), re.S)[0]
        return [
            [' '.join(re.sub(r'<[^>]+>', '', cell).split()) for cell in re.findall(r'<t[hd]\b.*?</t[hd]>', row, re.S)]
            for row in re.findall(r'<tr.*?</tr>', table, re.S)
        ]

    def test_permission(self):
        for codename, status in (('view_assignment', 200), ('change_assignment', 200), ('view_member', 403)):
            with self.subTest(codename=codename):
                user = self.user_with(codename)
                self.assertEqual(self.page(user=user).status_code, status)
                user.member.delete()

    def test_anonymous_is_sent_to_login(self):
        self.assertRedirects(self.client.get(URL), f'/accounts/login/?next={URL}', fetch_redirect_response=False)

    def test_default_years(self):
        response = self.page()
        self.assertEqual(self.compared(response), [2025, 2026])
        for name, selected in (('year1', 2025), ('year2', 2026)):
            select = re.search(rf'<select[^>]*name="{name}".*?</select>', response.content.decode(), re.S)[0]
            self.assertEqual(re.findall(r'<option value="(\d+)"', select), [str(y) for y in range(2021, 2027)])
            self.assertEqual(re.findall(r'<option value="(\d+)" selected', select), [str(selected)])

    def test_chosen_years(self):
        response = self.page('?year1=2022&year2=2024')
        self.assertEqual(self.compared(response), [2022, 2024])
        self.assertEqual(self.table(response)[0], ['Monat', '2022', '2024'])
        for year in (2022, 2024):
            self.assertContains(response, f'<option value="{year}" selected>{year}</option>')

    def test_invalid_year_falls_back_to_default(self):
        user = self.user_with('view_assignment')
        for raw in ('abc', '1900', '999999999', '2020', '2027', ''):
            with self.subTest(raw=raw):
                self.assertEqual(self.compared(self.page(f'?year1={raw}&year2=2024', user)), [2025, 2024])
                self.assertEqual(self.compared(self.page(f'?year1=2024&year2={raw}', user)), [2024, 2026])

    def test_table(self):
        self.job(2025, 1, slots=10, amounts=(1, 1.5))
        self.job(2025, 2, slots=8)
        self.job(2025, 12, slots=4, amounts=(1,))
        self.job(2026, 3, slots=6, amounts=(0.25,))
        response = self.page()
        header, columns, *months, total = self.table(response)
        self.assertEqual(header, ['Monat', '2025', '2026'])
        self.assertEqual(columns, ['Ausgeschrieben', 'Belegt'] * 2)
        self.assertEqual([row[0] for row in months], [
            'Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November',
            'Dezember',
        ])
        self.assertEqual(months[0][1:], ['10 (10)', '2,50 (2,50)', '– (0)', '– (0)'])
        self.assertEqual(months[1][1:], ['8 (18)', '0 (2,50)', '– (0)', '– (0)'])
        self.assertEqual(months[2][1:], ['– (18)', '– (2,50)', '6 (6)', '0,25 (0,25)'])
        self.assertEqual(months[11][1:], ['4 (22)', '1 (3,50)', '– (6)', '– (0,25)'])
        self.assertEqual(total, ['Gesamttotal', '22', '3,50', '6', '0,25'])

    def test_hint_explains_columns_and_brackets(self):
        response = self.page()
        for text in ('«Ausgeschrieben» ist die Summe der Plätze', '«Belegt» die Summe der Werte aller Zuweisungen',
                     'Bevorstehende Einsätze zählen mit, abgesagte nicht',
                     'In Klammern steht das laufende Total seit Jahresbeginn'):
            self.assertContains(response, text)

    def test_upcoming_jobs_count(self):
        self.job(2026, 10, slots=6, amounts=(1,))  # nach TODAY
        _, _, *months, total = self.table(self.page())
        self.assertEqual(months[9], ['Oktober', '– (0)', '– (0)', '6 (6)', '1 (1)'])
        self.assertEqual(total[3:], ['6', '1'])

    def test_year_without_jobs(self):
        _, _, *months, total = self.table(self.page('?year1=2021'))
        self.assertEqual({tuple(row[1:3]) for row in months}, {('– (0)', '– (0)')})
        self.assertEqual(total[1:3], ['0', '0'])

    def test_menu(self):
        content = self.page().content.decode()
        self.assertRegex(content, r'<div class="collapse show" id="assman">')
        for url in ('/manage/assignments', '/manage/assignments/catch-up', URL):
            self.assertIn(f'href="{url}"', content)
        self.assertIn(f'menu-year-comparison" href="{URL}"', content)
        self.client.force_login(self.anna.user)
        self.assertNotContains(self.client.get('/', follow=True), 'menu-year-comparison')

    def test_query_count_is_constant(self):
        user = self.user_with('view_assignment')

        def count():
            with CaptureQueriesContext(connection) as queries:
                self.page(user=user)
            return len(queries)

        self.job(2025, 1, amounts=(1,))
        count()  # Caches füllen
        before = count()
        for month in range(1, 13):
            self.job(2026, month, amounts=(1, 1))
        self.assertEqual(count(), before)
