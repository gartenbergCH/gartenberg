import datetime
import json
import re
from decimal import Decimal
from fractions import Fraction
from unittest import mock

from django.contrib.auth.models import Permission
from django.db import connection
from django.test import SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from juntagrico.entity.depot import Depot
from juntagrico.entity.jobs import ActivityArea, Assignment, JobType, RecuringJob
from juntagrico.entity.location import Location
from juntagrico.entity.member import Member
from juntagrico.entity.share import Share
from juntagrico.entity.subs import Subscription, SubscriptionPart
from juntagrico.entity.subtypes import SubscriptionBundle, SubscriptionCategory, SubscriptionType

from gartenberg.key_figures import history
from gartenberg.key_figures.charts import FRANCS, PERCENT, format_value, yearly_charts
from gartenberg.key_figures.data import (
    AssignmentRow, MembershipRow, OperatingData, PartRow, ShareRow, Span, SubscriptionRow, SurchargeRow,
)
from gartenberg.key_figures.revenue import subscription_revenue
from gartenberg.key_figures.yearly import reporting_dates, round_half_up, year_figures

YEARLY = '/manage/key-figures/yearly'
SUBSCRIPTIONS = '/manage/key-figures/subscriptions'
SHARES = '/manage/key-figures/shares'

PRICES = {'Ganz': 1200, 'Halb': 600, 'Mini Korb': 300, 'Halb Probekorb': 200}
REQUIRED = {'Ganz': 8, 'Halb': 4, 'Mini Korb': 2, 'Halb Probekorb': 1}


def day(text):
    """'1.7.2026' als Datum."""
    d, m, y = text.split('.')
    return datetime.date(int(y), int(m), int(d))


def span(start, end=None):
    return Span(day(start), end and day(end))


class Farm(OperatingData):
    """Betriebsdaten ohne Datenbank; jedes Abo hat ein Mitglied mit derselben Id."""

    def __init__(self):
        self.subscriptions, self.parts, self.memberships, self.shares = [], [], [], []
        self.absences, self.surcharges, self.job_days, self.assignments = [], [], [], []

    def subscription(self, *parts, start=None, end=None):
        """Abo mit Bestandteilen (Typ, Beginn, Ende); ohne Angabe beginnt es mit dem ersten Bestandteil."""
        pk = len(self.subscriptions) + 1
        self.subscriptions.append(SubscriptionRow(pk, span(start or parts[0][1], end), pk))
        self.memberships.append(MembershipRow(pk, pk, span(start or parts[0][1])))
        for name, part_start, part_end in parts:
            self.part(pk, name, part_start, part_end)
        return pk

    def part(self, subscription, name, start, end=None, category='Gemüse', bundle='Gemüse', price=None):
        self.parts.append(PartRow(
            len(self.parts) + 1, subscription, span(start, end), category, bundle, name,
            Decimal(PRICES.get(name, 0) if price is None else price), Decimal(REQUIRED.get(name, 0)), 'Probe' in name))
        self.parts.sort(key=lambda p: (p.span.start, p.id))

    def work(self, date, member, amount=1):
        self.job_days.append(day(date))
        self.assignments.append(AssignmentRow(day(date), member, Decimal(str(amount))))

    def surcharge(self, subscription, date, amount=0, required=0):
        self.surcharges.append(SurchargeRow(subscription, day(date), Decimal(amount), Decimal(required)))

    def year(self, stichtag):
        return year_figures(self, day(stichtag))


class HistoryTest(SimpleTestCase):
    def setUp(self):
        self.farm = Farm()

    def active(self, date):
        return history.active_subscriptions(self.farm, day(date))

    def test_subscription_counts_once_until_its_last_day(self):
        pk = self.farm.subscription(('Halb', '1.1.2026', '31.12.2026'), end='31.12.2026')
        self.farm.part(pk, 'Mehl', '1.1.2026', '31.12.2026', category='Hofprodukte')
        self.farm.part(pk, 'Eier', '1.1.2026', '31.12.2026', category='Hofprodukte')
        self.assertEqual([self.active(d) for d in ('31.12.2025', '1.1.2026', '31.12.2026', '1.1.2027')], [0, 1, 1, 0])

    def test_interruption_does_not_count(self):
        self.farm.subscription(('Halb', '1.1.2026', '31.3.2026'), ('Halb', '1.6.2026', None))
        self.assertEqual([self.active(d) for d in ('31.3.2026', '1.4.2026', '1.6.2026')], [1, 0, 1])

    def test_primary_member_must_belong_to_subscription(self):
        self.farm.subscription(('Halb', '1.1.2026', None))
        self.farm.memberships = [MembershipRow(1, 1, span('1.1.2026', '30.6.2026')), MembershipRow(1, 7, span('1.1.2026'))]
        self.assertEqual([self.active('30.6.2026'), self.active('1.7.2026')], [1, 0])

    def test_shares(self):
        self.farm.shares = [
            ShareRow(1, span('12.4.2021')), ShareRow(1, span('12.4.2021', '31.12.2025')), ShareRow(2, Span(None)),
        ]
        counts = [history.active_shares(self.farm, day(d)) for d in ('11.4.2021', '12.4.2021', '31.12.2025', '1.1.2026')]
        self.assertEqual(counts, [0, 2, 2, 1])
        self.assertEqual(history.first_share_day(self.farm), day('12.4.2021'))
        self.assertIsNone(history.first_subscription_day(self.farm))

    def test_resolution_limits(self):
        start = day('1.1.2024')
        for length, expected in ((1, 'Tageswerte'), (90, 'Tageswerte'), (91, 'Wochenwerte'), (730, 'Wochenwerte'), (731, 'Monatswerte')):
            with self.subTest(length=length):
                self.assertEqual(history.reporting_days(start, start + datetime.timedelta(days=length - 1))[0], expected)

    def test_weeks_and_months_end_with_last_day_in_period(self):
        months = history.reporting_days(day('1.1.2024'), day('15.2.2026'))[1]
        self.assertEqual(months[:2] + months[-2:], [day('31.1.2024'), day('29.2.2024'), day('31.1.2026'), day('15.2.2026')])
        weeks = history.reporting_days(day('1.1.2026'), day('30.6.2026'))[1]
        self.assertEqual(weeks[:2] + weeks[-2:], [day('4.1.2026'), day('11.1.2026'), day('28.6.2026'), day('30.6.2026')])

    def test_value_axis(self):
        for values, axis in (([159, 169], (100, 200)), ([200, 200], (200, 300)), ([0], (0, 100)), ([95, 210], (0, 300))):
            with self.subTest(values=values):
                self.assertEqual(history.value_axis(values), axis)


class YearlySubscriptionFiguresTest(SimpleTestCase):
    def setUp(self):
        self.farm = Farm()

    def test_reporting_dates(self):
        self.farm.subscription(('Halb', '1.6.2021', None))
        self.farm.shares = [ShareRow(1, span('12.12.2020'))]
        dates = reporting_dates(self.farm, day('15.3.2023'))
        self.assertEqual(dates, [day('31.12.2020'), day('31.12.2021'), day('31.12.2022'), day('15.3.2023')])
        self.assertEqual(reporting_dates(Farm(), day('15.3.2023')), [])

    def test_future_events_do_not_count(self):
        self.farm.subscription(('Halb', '1.1.2025', '30.6.2027'), end='30.6.2027')
        figures = self.farm.year('15.3.2027')
        self.assertEqual((figures.active_subscriptions, figures.canceled), (1, 0))
        figures = self.farm.year('30.6.2027')
        self.assertEqual((figures.active_subscriptions, figures.canceled), (1, 1))

    def test_starts_by_first_vegetable_part(self):
        self.farm.subscription(('Halb Probekorb', '1.3.2026', '31.5.2026'), ('Halb', '31.5.2026', None))
        self.farm.subscription(('Halb', '1.3.2026', '1.7.2026'), ('Ganz', '1.7.2026', None))
        self.farm.part(self.farm.subscription(start='1.3.2026'), 'Mehl', '1.3.2026', category='Hofprodukte')
        figures = self.farm.year('31.12.2026')
        self.assertEqual((figures.trials_started, figures.regular_started, figures.canceled), (1, 1, 0))

    def test_size_changes(self):
        self.farm.subscription(('Halb', '1.1.2025', '1.7.2026'), ('Ganz', '1.7.2026', None))
        self.farm.subscription(('Halb', '1.1.2025', '31.12.2025'), ('Mini Korb', '1.1.2026', None))
        self.farm.subscription(('Halb', '1.1.2025', '31.12.2025'), ('Halb', '1.1.2026', None))
        self.farm.subscription(('Halb Probekorb', '1.1.2026', '31.3.2026'), ('Ganz', '1.4.2026', None))
        figures = self.farm.year('31.12.2026')
        self.assertEqual((figures.upgrades, figures.downgrades), (1, 1))
        self.assertEqual(self.farm.year('30.6.2026').upgrades, 0)
        self.assertEqual(self.farm.year('31.12.2025').downgrades, 0)

    def test_holiday_stops(self):
        self.farm.subscription(('Halb', '1.1.2025', '1.12.2025'), ('Halb', '1.2.2026', None))
        self.farm.subscription(('Halb', '1.1.2025', '1.5.2025'), ('Halb', '11.5.2025', None))
        self.farm.absences = [span('1.8.2026', '31.8.2026')]
        self.assertEqual([self.farm.year(f'31.12.{y}').holiday_stops for y in (2024, 2025, 2026, 2027)], [0, 1, 2, 0])

    def test_holiday_stop_of_one_month_from_month_end(self):
        self.farm.subscription(('Halb', '1.1.2025', '31.1.2025'), ('Halb', '28.2.2025', None))
        self.farm.subscription(('Halb', '1.1.2025', '31.1.2025'), ('Halb', '27.2.2025', None))
        self.assertEqual(self.farm.year('31.12.2025').holiday_stops, 1)

    def test_extended_trials(self):
        self.farm.subscription(('Halb Probekorb', '1.7.2026', '30.9.2026'), ('Halb', '1.1.2027', None))
        self.farm.subscription(('Halb Probekorb', '1.7.2026', '30.9.2026'))
        self.farm.subscription(('Halb Probekorb', '1.7.2026', '30.9.2026'))
        self.farm.subscription(('Halb Probekorb', '1.12.2026', None))
        self.assertEqual(self.farm.year('31.12.2026').trials_extended_percent, Decimal('33.3'))
        self.assertIsNone(self.farm.year('31.12.2027').trials_extended_percent)

    def test_members_count_once(self):
        self.farm.shares = [ShareRow(1, span('1.1.2026'))] * 3 + [
            ShareRow(2, span('1.1.2026', '31.12.2026')), ShareRow(3, span('1.1.2026', '30.12.2026')), ShareRow(4, Span(None)),
        ]
        self.assertEqual(self.farm.year('31.12.2026').cooperative_members, 2)

    def test_basket_sizes(self):
        self.farm.subscription(('Halb', '1.1.2026', '31.12.2026'), ('Ganz', '31.12.2026', None))
        self.farm.subscription(('Mini Korb', '1.1.2026', '31.12.2026'))
        self.farm.subscription(('Halb', '1.1.2026', None))
        self.farm.subscription(('Halb Probekorb', '1.12.2026', None))
        figures = self.farm.year('31.12.2026')
        self.assertEqual(dict(figures.basket_sizes), {'Ganz': 1, 'Halb': 1, 'Mini Korb': 1})
        self.assertEqual(figures.harvest_shares, Decimal('1.75'))
        self.assertEqual(figures.active_subscriptions, history.active_subscriptions(self.farm, day('31.12.2026')))

    def test_farm_products(self):
        self.farm.part(1, 'Dinkel', '1.1.2025', '31.12.2025', category='Hofprodukte', bundle='Mehl')
        self.farm.part(1, 'Roggen', '1.7.2026', category='Hofprodukte', bundle='Mehl')
        self.farm.part(1, '1 Einsatz', '1.1.2026', category=None, bundle='Einsatz nachholen')
        self.assertEqual(dict(self.farm.year('31.12.2025').farm_products), {('Mehl', 'Dinkel'): 1})
        self.assertEqual(dict(self.farm.year('31.12.2026').farm_products), {('Mehl', 'Roggen'): 1})


class YearlyAssignmentFiguresTest(SimpleTestCase):
    def setUp(self):
        self.farm = Farm()

    def test_no_value_without_jobs(self):
        self.farm.subscription(('Halb', '1.1.2026', None))
        figures = self.farm.year('31.12.2026')
        self.assertIsNone(figures.assignments_done)
        self.assertIsNone(figures.assignments_required)
        self.assertIsNone(figures.obligation_met_percent)
        self.farm.job_days = [day('5.5.2026')]
        figures = self.farm.year('31.12.2026')
        self.assertEqual((figures.assignments_done, figures.assignments_missing, figures.saturdays), (0, 4, 0))

    def test_no_compensation_between_subscriptions(self):
        for amount in (6, 1):
            self.farm.work('5.5.2026', self.farm.subscription(('Halb', '1.1.2026', None)), amount)
        figures = self.farm.year('31.12.2026')
        self.assertEqual((figures.assignments_required, figures.assignments_done, figures.assignments_missing), (8, 7, 3))
        self.assertEqual(figures.obligation_met_percent, 50)

    def test_required_is_proportional_to_days(self):
        self.farm.job_days = [day('5.5.2024'), day('5.5.2026')]
        self.farm.subscription(('Ganz', '1.7.2026', None))
        self.assertEqual(self.farm.year('31.12.2026').assignments_required, 4)
        # Schaltjahr: 183 von 366 Tagen sind genau die Hälfte
        self.farm = Farm()
        self.farm.job_days = [day('5.5.2024')]
        self.farm.subscription(('Halb Probekorb', '2.7.2024', None))
        self.assertEqual(self.farm.year('31.12.2024').assignments_required, 1)
        self.assertEqual(self.farm.year('30.12.2024').assignments_required, 0)

    def test_change_on_same_day_counts_day_once(self):
        self.farm.job_days = [day('5.5.2026')]
        self.farm.subscription(('Halb', '1.1.2026', '1.7.2026'), ('Halb', '1.7.2026', None))
        self.farm.surcharge(1, '1.1.2026', required=Decimal('0.499'))
        self.assertEqual(self.farm.year('31.12.2026').assignments_required, 4)

    def test_surcharges_change_required_but_not_below_zero(self):
        self.farm.job_days = [day('5.5.2026')]
        self.farm.subscription(('Halb', '1.1.2026', None))
        self.farm.surcharge(1, '1.6.2026', required=-8)
        figures = self.farm.year('31.12.2026')
        self.assertEqual((figures.assignments_required, figures.obligation_met_percent), (0, None))
        self.assertEqual(self.farm.year('31.5.2026').assignments_required, 2)

    def test_ended_subscription_counts_for_missing_but_is_not_rated(self):
        self.farm.job_days = [day('5.5.2026')]
        self.farm.subscription(('Ganz', '1.1.2026', '30.6.2026'), end='30.6.2026')
        figures = self.farm.year('31.12.2026')
        self.assertEqual((figures.assignments_required, figures.assignments_missing, figures.obligation_met_percent), (4, 4, None))
        self.assertEqual(self.farm.year('30.6.2026').obligation_met_percent, 0)

    def test_small_rest_is_met(self):
        for amount in (3.75, 3.5):
            self.farm.work('5.5.2026', self.farm.subscription(('Halb', '1.1.2026', None)), amount)
        figures = self.farm.year('31.12.2026')
        self.assertEqual((figures.obligation_met_percent, figures.assignments_missing), (50, 1))

    def test_assignment_counts_for_subscription_on_that_day(self):
        for _ in range(2):
            self.farm.subscription(('Halb', '1.1.2026', None))
        self.farm.memberships += [MembershipRow(1, 9, span('1.1.2026', '30.6.2026')), MembershipRow(2, 9, span('1.7.2026'))]
        self.farm.work('30.6.2026', 9, 4)
        self.farm.work('1.7.2026', 9, 1)
        figures = self.farm.year('31.12.2026')
        self.assertEqual((figures.assignments_missing, figures.obligation_met_percent), (3, 50))

    def test_saturdays(self):
        for member in range(5):
            self.farm.work('2.5.2026', member, 0.5)
        self.farm.work('3.5.2026', 1)
        self.farm.job_days.append(day('9.5.2026'))
        figures = self.farm.year('31.12.2026')
        self.assertEqual((figures.saturdays, figures.saturday_assignments, figures.assignments_done), (1, 5, Decimal('3.5')))

    def test_rounding(self):
        self.assertEqual([round_half_up(Fraction(v)) for v in ('0', '0.4999', '0.5', '1.5', '2.5')], [0, 0, 1, 2, 3])


@override_settings(FORMER_SUBSCRIPTION_PRICES={})
class RevenueTest(SimpleTestCase):
    def setUp(self):
        self.farm = Farm()

    def revenue(self, stichtag='31.12.2026'):
        return subscription_revenue(self.farm, day(stichtag))

    def test_months(self):
        for start, end, stichtag, expected in (
            ('1.7.2026', None, '31.12.2026', 600),
            ('15.3.2026', None, '31.12.2026', 1000),
            ('16.3.2026', None, '31.12.2026', 900),
            ('1.1.2026', '14.3.2026', '31.12.2026', 200),
            ('1.1.2026', '15.3.2026', '31.12.2026', 300),
            ('1.1.2025', None, '3.2.2026', 200),
            ('16.12.2026', None, '31.12.2026', 0),
            ('1.1.2027', None, '31.12.2026', 0),
        ):
            with self.subTest(start=start, end=end, stichtag=stichtag):
                self.farm = Farm()
                self.farm.subscription(('Ganz', start, end))
                self.assertEqual(self.revenue(stichtag), expected)

    def test_holiday_stop_does_not_reduce(self):
        self.farm.subscription(('Ganz', '1.1.2026', '31.3.2026'), ('Ganz', '1.6.2026', None))
        self.assertEqual(self.revenue(), 1200)

    def test_change_of_size_counts_each_month_once(self):
        self.farm.subscription(('Ganz', '1.1.2026', '30.6.2026'), ('Halb', '30.6.2026', None))
        self.assertEqual(self.revenue(), 900)

    def test_farm_products_have_no_successor(self):
        self.farm.part(1, 'Mehl', '1.1.2026', '31.3.2026', category='Hofprodukte', price=120)
        self.farm.part(1, 'Mehl', '1.6.2026', category='Hofprodukte', price=120)
        self.farm.part(1, '1 Einsatz', '1.1.2026', category=None, price=999)
        self.assertEqual(self.revenue(), 100)

    def test_trial_counts_fully_in_year_of_start(self):
        self.farm.subscription(('Halb Probekorb', '1.11.2025', '31.1.2026'))
        self.assertEqual([self.revenue('31.12.2025'), self.revenue()], [200, 0])

    def test_surcharges(self):
        self.farm.subscription(('Ganz', '1.1.2026', None))
        self.farm.surcharge(1, '1.5.2026', -100)
        self.farm.surcharge(1, '1.5.2025', -100)
        self.assertEqual([self.revenue(), self.revenue('30.4.2026')], [1100, 400])

    def test_former_prices(self):
        self.farm.subscription(('Ganz', '1.1.2020', None))
        self.farm.subscription(('Halb', '1.1.2020', None))
        with override_settings(FORMER_SUBSCRIPTION_PRICES={2025: {'Halb': 700}, 2023: {'Ganz': 1400, 'Halb': 900}}):
            values = [self.revenue(f'31.12.{year}') for year in (2022, 2023, 2024, 2025, 2026)]
        self.assertEqual(values, [2300, 2300, 1900, 1900, 1800])


class ChartsTest(SimpleTestCase):
    TODAY = day('15.3.2027')

    def charts(self, farm):
        return {c['title']: c for c in yearly_charts([year_figures(farm, d) for d in reporting_dates(farm, self.TODAY)], self.TODAY)}

    def test_order_and_start_year(self):
        farm = Farm()
        farm.shares = [ShareRow(1, span('1.5.2021'))]
        farm.subscription(('Halb', '1.1.2022', None))
        farm.part(1, 'Dinkel', '1.1.2025', category='Hofprodukte', bundle='Mehl')
        farm.work('5.5.2023', 1)
        charts = self.charts(farm)
        self.assertEqual(list(charts), [
            'Unterjährige neue Abos', 'Aboveränderungen', 'Ferienstops', 'Verlängerte Probeabos', 'Genossenschafter',
            'Aktive Abos', 'Gemüseabos', 'Hofprodukte: Mehl', 'Aboumsatz', 'Arbeitseinsätze', 'Samstage mit Einsätzen',
            'Samstagseinsätze', 'Abos mit erfüllter Einsatzpflicht',
        ])
        self.assertEqual(charts['Genossenschafter']['labels'], list(range(2021, 2028)))
        self.assertEqual(charts['Arbeitseinsätze']['labels'], list(range(2023, 2028)))
        self.assertEqual(charts['Hofprodukte: Mehl']['labels'], [2025, 2026, 2027])
        # Nie ein Wert ungleich null: alle Jahre bleiben stehen
        self.assertEqual(charts['Ferienstops']['labels'], list(range(2021, 2028)))
        self.assertEqual(charts['Verlängerte Probeabos']['series'][0]['texts'], ['–'] * 7)
        self.assertEqual(charts['Verlängerte Probeabos']['series'][0]['values'], [None] * 7)
        self.assertEqual(charts['Verlängerte Probeabos']['axis'], {'min': 0, 'max': 100})
        self.assertTrue(all(c['provisional'] for c in charts.values()))
        self.assertEqual(len(charts['Aboveränderungen']['series']), 3)

    def test_new_farm_product_is_zero_in_earlier_years(self):
        farm = Farm()
        farm.part(1, 'Dinkel', '1.1.2025', category='Hofprodukte', bundle='Mehl')
        farm.part(1, 'Roggen', '1.1.2026', category='Hofprodukte', bundle='Mehl')
        farm.subscription(('Halb', '1.1.2025', None))
        chart = self.charts(farm)['Hofprodukte: Mehl']
        self.assertEqual(chart['labels'], [2025, 2026, 2027])
        self.assertEqual({s['label']: s['values'] for s in chart['series']}, {'Dinkel': [1, 1, 1], 'Roggen': [0, 1, 1]})

    def test_year_without_ended_trial_is_a_gap(self):
        farm = Farm()
        for year in (2024, 2026):
            farm.subscription(('Halb Probekorb', f'1.1.{year}', f'31.3.{year}'), ('Halb', f'1.4.{year}', None))
        chart = self.charts(farm)['Verlängerte Probeabos']
        self.assertEqual(chart['labels'], [2024, 2025, 2026, 2027])
        self.assertEqual(chart['series'][0]['values'], [100, None, 100, None])
        self.assertEqual(chart['series'][0]['texts'], ['100%', '–', '100%', '–'])

    def test_every_figure_is_described(self):
        farm = Farm()
        farm.subscription(('Halb', '1.1.2026', None))
        for title, chart in self.charts(farm).items():
            with self.subTest(title):
                self.assertTrue(chart['description'] or all(s['description'] for s in chart['series']))
        self.assertIn('bis und mit 2023: Ganz 1400 CHF, Halb 900 CHF', self.charts(farm)['Aboumsatz']['description'])

    def test_format(self):
        for value, unit, text in (
            (None, 'count', '–'), (0, 'count', '0'), (Decimal('100'), 'count', '100'), (Decimal('80.50'), 'count', '80.5'),
            (Decimal('77.8'), PERCENT, '77.8%'), (Decimal('100.0'), PERCENT, '100%'), (Decimal('123456'), FRANCS, '123’456 CHF'),
        ):
            with self.subTest(text):
                self.assertEqual(format_value(value, unit), text)


@override_settings(STORAGES={
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class KeyFiguresPageTest(TestCase):
    TODAY = day('15.3.2027')

    @classmethod
    def setUpTestData(cls):
        cls.depot = Depot.objects.create(name='Hof', weekday=2, location=Location.objects.create(name='Hof'))
        vegetables = SubscriptionBundle.objects.create(
            long_name='Gemüse', category=SubscriptionCategory.objects.create(name='Gemüse'))
        SubscriptionCategory.objects.create(name='Hofprodukte')
        cls.types = {
            name: SubscriptionType.objects.create(
                name=name, bundle=vegetables, price=PRICES[name], required_assignments=REQUIRED[name],
                trial_days=90 if 'Probe' in name else 0)
            for name in PRICES
        }
        cls.anna = cls.member('Anna')
        cls.viewer = cls.member('Karin').user
        cls.viewer.user_permissions.add(Permission.objects.get(codename='view_key_figures'))

    def setUp(self):
        patcher = mock.patch('gartenberg.key_figures.views.timezone.localdate', return_value=self.TODAY)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client.force_login(self.viewer)

    @staticmethod
    def member(first_name):
        return Member.objects.create(
            first_name=first_name, last_name='Muster', email=f'{first_name.lower()}@e2e-test.local',
            addr_street='Weg 1', addr_zipcode='5000', addr_location='Aarau', phone='079 111 11 11', confirmed=True)

    def subscription(self, member, start, name='Halb'):
        start = day(start)
        subscription = Subscription.objects.create(depot=self.depot, activation_date=start, start_date=start)
        SubscriptionPart.objects.create(subscription=subscription, type=self.types[name], activation_date=start)
        member.join_subscription(subscription, True)
        subscription.subscriptionmembership_set.update(join_date=start)
        return subscription

    def share(self, member, paid):
        return Share.objects.create(member=member, paid_date=paid and day(paid))

    def assignment(self, member, time, amount=1, canceled=False):
        area = ActivityArea.objects.get_or_create(name='Anbau')[0]
        job_type = JobType.objects.get_or_create(
            name='Jäten', activityarea=area, default_duration=2, location=self.depot.location)[0]
        job = RecuringJob.objects.create(type=job_type, slots=4, time=time)
        Assignment.objects.create(job=job, member=member, amount=amount)
        RecuringJob.objects.filter(pk=job.pk).update(canceled=canceled)

    def data(self, response):
        return json.loads(re.search(r'<script id="key-figures-data"[^>]*>(.*?)</script>', response.content.decode(), re.S)[1])

    def yearly(self):
        return {chart['title']: chart for chart in self.data(self.client.get(YEARLY))}

    def test_access_and_menu(self):
        for url in (YEARLY, SUBSCRIPTIONS, SHARES):
            with self.subTest(url):
                self.client.force_login(self.viewer)
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, '<div class="collapse show" id="keyfigures">')
                self.client.force_login(self.anna.user)
                self.assertEqual(self.client.get(url).status_code, 403)
                self.client.logout()
                self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.anna.user)
        self.assertNotContains(self.client.get('/'), 'Kennzahlen')
        self.client.force_login(self.viewer)
        self.assertContains(self.client.get('/'), '<div class="collapse" id="keyfigures">')

    def test_yearly_page(self):
        self.subscription(self.anna, '1.1.2025')
        response = self.client.get(YEARLY)
        self.assertContains(response, 'Zwischenstand per 15.03.2027')
        self.assertContains(response, '2027*')
        self.assertContains(response, '600 CHF')
        self.assertNotContains(response, 'key-figures-missing')

    def test_loaded_from_database(self):
        subscription = self.subscription(self.anna, '1.1.2026')
        # 23:30 UTC am Freitag ist in der Schweiz bereits Samstag
        self.assignment(self.anna, datetime.datetime(2026, 5, 1, 23, 30, tzinfo=datetime.UTC), 1.5)
        self.assignment(self.anna, datetime.datetime(2026, 5, 2, 8, 0, tzinfo=datetime.UTC), canceled=True)
        self.share(self.anna, '1.2.2026')
        self.share(self.anna, None)
        charts = self.yearly()
        self.assertEqual([s['values'][0] for s in charts['Arbeitseinsätze']['series']], [1.5, 4, 3])
        self.assertEqual(charts['Samstage mit Einsätzen']['series'][0]['values'][0], 1)
        self.assertEqual(charts['Genossenschafter']['series'][0]['values'], [1, 1])
        # Eine Korrektur wirkt beim nächsten Aufruf auch auf vergangene Jahre
        Subscription.objects.filter(pk=subscription.pk).update(deactivation_date=day('31.12.2026'))
        self.assertEqual(self.yearly()['Aboveränderungen']['series'][0]['values'], [1, 0])

    def test_missing_type_is_named(self):
        self.subscription(self.anna, '1.1.2026')
        SubscriptionType.objects.filter(name='Halb').update(name='Halber Korb')
        SubscriptionCategory.objects.filter(name='Hofprodukte').delete()
        self.assertContains(self.client.get(YEARLY), 'Kategorie «Hofprodukte», Abo-Typ «Halb».')

    def test_without_data(self):
        for url in (YEARLY, SUBSCRIPTIONS, SHARES):
            with self.subTest(url):
                response = self.client.get(url)
                self.assertContains(response, 'key-figures-empty')
                self.assertNotContains(response, 'Gesamter Zeitraum')

    def test_constant_number_of_queries(self):
        def queries(url):
            with CaptureQueriesContext(connection) as captured:
                self.assertEqual(self.client.get(url).status_code, 200)
            return len(captured)

        def add(numbers):
            for i in numbers:
                member = self.member(f'Mitglied{i}')
                self.subscription(member, f'1.1.{2020 + i % 6}')
                self.share(member, '1.1.2025')
                self.assignment(member, timezone.make_aware(datetime.datetime(2026, 5, 2)))

        add(range(2))
        before = [queries(url) for url in (YEARLY, SUBSCRIPTIONS, SHARES)]
        add(range(2, 10))
        self.assertEqual([queries(url) for url in (YEARLY, SUBSCRIPTIONS, SHARES)], before)

    def test_period(self):
        self.share(self.anna, '12.4.2021')
        for query, start, end, invalid in (
            ('', '14.2.2027', '15.3.2027', False),
            ('?start=2027-01-01&end=2028-01-01', '1.1.2027', '15.3.2027', False),
            ('?start=2000-01-01&end=2021-05-01', '12.4.2021', '1.5.2021', False),
            ('?start=2027-02-01&end=2027-01-01', '14.2.2027', '15.3.2027', True),
            ('?start=quatsch', '14.2.2027', '15.3.2027', True),
            ('?end=2020-01-01', '14.2.2027', '15.3.2027', True),
        ):
            with self.subTest(query):
                response = self.client.get(SHARES + query)
                self.assertEqual((response.context['start'], response.context['end']), (day(start), day(end)))
                (self.assertContains if invalid else self.assertNotContains)(response, 'key-figures-invalid-period')

    def test_presets_and_resolution(self):
        self.share(self.anna, '12.4.2021')
        response = self.client.get(SHARES)
        self.assertContains(response, 'Tageswerte, 30 Werte. Daten gibt es seit der ersten Bezahlung eines Anteilscheins am 12.04.2021.')
        presets = {p['label']: p for p in response.context['presets']}
        self.assertEqual([p['label'] for p in presets.values() if p['active']], ['Letzte 30 Tage'])
        self.assertEqual(presets['Gesamter Zeitraum']['start'], day('12.4.2021'))
        response = self.client.get(f'{SHARES}?start=2021-04-12&end=2027-03-15')
        self.assertEqual([p['label'] for p in response.context['presets'] if p['active']], ['Gesamter Zeitraum'])
        self.assertEqual(response.context['resolution'], 'Monatswerte')
        self.assertEqual(response.context['rows'][0], ('15.03.2027', '1'))
        chart = self.data(response)
        self.assertEqual(chart['axis'], {'min': 0, 'max': 100})
        self.assertEqual(chart['labels'][-1], '15.03.2027')

    def test_history_shows_correction(self):
        subscription = self.subscription(self.anna, '1.3.2027')
        self.assertEqual(sum(self.data(self.client.get(SUBSCRIPTIONS))['series'][0]['values']), 15)
        SubscriptionPart.objects.filter(subscription=subscription).update(activation_date=day('1.2.2027'))
        subscription.subscriptionmembership_set.update(join_date=day('1.2.2027'))
        Subscription.objects.filter(pk=subscription.pk).update(activation_date=day('1.2.2027'))
        self.assertEqual(sum(self.data(self.client.get(SUBSCRIPTIONS))['series'][0]['values']), 30)
