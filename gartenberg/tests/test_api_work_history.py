"""Anteilschein-Wert und Work-History der API (openspec: extend-api-for-share-cancellation)."""
import datetime
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from juntagrico.entity.jobs import ActivityArea, Assignment, JobType, RecuringJob
from juntagrico.entity.location import Location
from juntagrico.entity.member import Member, Share, SubscriptionMembership
from juntagrico.entity.subs import Subscription, SubscriptionPart
from juntagrico.entity.subtypes import SubscriptionType

from gartenberg.tests.test_api import D, SubscriptionTestBase

ZURICH = ZoneInfo('Europe/Zurich')


def member(first_name, email):
    return Member.objects.create(
        first_name=first_name, last_name='Test', email=email, addr_street='x 1', addr_zipcode='5000',
        addr_location='Aarau', phone='1', confirmed=True)


class WorkHistoryBase(SubscriptionTestBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.job_type = JobType.objects.create(
            name='Jäten', activityarea=ActivityArea.objects.create(name='Feld'), default_duration=2,
            location=Location.objects.create(name='Acker'))
        cls.other = member('Hans', 'hans@e2e-test.local')

    def membership(self, sub, who, join, leave=None):
        # bulk_create umgeht die Konsistenzprüfungen von juntagrico (z.B. überlappende Abos), die Altdaten kennen
        SubscriptionMembership.objects.bulk_create(
            [SubscriptionMembership(member=who, subscription=sub, join_date=join, leave_date=leave)])

    def primary(self, sub, who):
        Subscription.objects.filter(pk=sub.pk).update(primary_member=who)

    def work(self, who, when, amount=1.0):
        """when: datetime (Ortszeit) oder date (12:00 Ortszeit)."""
        if not isinstance(when, datetime.datetime):
            when = datetime.datetime.combine(when, datetime.time(12), tzinfo=ZURICH)
        job = RecuringJob.objects.create(type=self.job_type, slots=5, time=when)
        return Assignment.objects.create(job=job, member=who, amount=amount)

    def history(self, who=None):
        response = self.get(f'/api/members/{(who or self.member).id}/work-history')
        self.assertEqual(response.status_code, 200)
        return response.json()

    def row_of(self, data, year):
        return next(row for row in data['assignment_years'] if row['year'] == year)


class ShareValueTest(WorkHistoryBase):
    def test_value_in_single_and_list(self):
        a = Share.objects.create(member=self.member, value=250, paid_date=D(2024, 1, 1))
        b = Share.objects.create(member=self.member, value=100.5)
        single = self.get(f'/api/shares/{a.id}').json()
        self.assertEqual(single['value'], '250.00')
        self.assertEqual(single['paid_date'], '2024-01-01')
        items = self.get(f'/api/shares?ids={a.id},{b.id}').json()['items']
        self.assertEqual([item['value'] for item in items], ['250.00', '100.50'])


class PartTypeTest(WorkHistoryBase):
    def test_required_assignments_and_trial_days(self):
        sub = self.sub(activation_date=D(2026, 3, 1))
        SubscriptionPart.objects.create(subscription=sub, type=self.regular, activation_date=D(2026, 3, 1))
        part_type = self.get(f'/api/subscriptions/{sub.id}').json()['parts'][0]['type']
        self.assertEqual(part_type['required_assignments'], 4.0)
        self.assertEqual(part_type['trial_days'], 0)
        self.assertEqual(part_type['name'], 'Gemüse')


class WorkHistoryTest(WorkHistoryBase):
    def test_unknown_member_and_auth(self):
        self.assertEqual(self.get('/api/members/999999/work-history').status_code, 404)
        self.assertEqual(self.get(f'/api/members/{self.member.id}/work-history', token=None).status_code, 401)

    def test_member_without_subscription(self):
        self.assertEqual(self.history(), {'member_id': self.member.id, 'subscriptions': [], 'assignment_years': []})

    def test_two_subscriptions_sorted_and_years_without_work(self):
        old = self.sub(activation_date=D(2021, 4, 1), cancellation_date=D(2022, 6, 1), deactivation_date=D(2022, 12, 31),
                       end_date=D(2022, 12, 31))
        new = self.sub(activation_date=D(2023, 1, 1))
        self.membership(old, self.member, D(2021, 4, 1), D(2022, 12, 31))
        self.membership(new, self.member, D(2023, 1, 1))
        self.work(self.member, D(2022, 5, 5), 1.5)
        data = self.history()
        self.assertEqual([s['id'] for s in data['subscriptions']], [old.id, new.id])
        years = [row['year'] for row in data['assignment_years']]
        self.assertEqual(years, list(range(2021, timezone.localdate().year + 1)))
        self.assertEqual(self.row_of(data, 2021), {'year': 2021, 'count': 0, 'amount': '0.00', 'subscriptions': []})
        row = self.row_of(data, 2022)
        self.assertEqual((row['count'], row['amount']), (1, '1.50'))
        self.assertEqual(row['subscriptions'], [{'subscription_id': old.id, 'count': 1, 'amount': '1.50'}])

    def test_primary_member_without_membership_entry_is_added_and_counts(self):
        sub = self.sub(activation_date=D(2024, 2, 1), cancellation_date=D(2024, 9, 1), deactivation_date=D(2024, 11, 30))
        self.primary(sub, self.member)
        self.work(self.member, D(2024, 6, 1))
        self.work(self.member, D(2024, 12, 1))  # nach dem Fenster
        data = self.history()
        memberships = data['subscriptions'][0]['memberships']
        self.assertEqual(memberships, [{'member': {'id': self.member.id, 'first_name': 'Franz', 'last_name': 'Muster'},
                                        'join_date': '2024-02-01', 'leave_date': '2024-11-30'}])
        self.assertEqual(self.row_of(data, 2024)['count'], 1)

    def test_co_member_window_and_work_counts_for_primary(self):
        sub = self.sub(activation_date=D(2022, 1, 1))
        self.primary(sub, self.member)
        self.membership(sub, self.member, D(2022, 1, 1))
        self.membership(sub, self.other, D(2022, 3, 1), D(2022, 9, 30))
        self.work(self.other, D(2022, 2, 28))  # vor Beitritt
        self.work(self.other, D(2022, 6, 1), 2)  # im Fenster, zählt für das Abo
        self.work(self.other, D(2022, 10, 1))  # nach Austritt
        data = self.history()
        self.assertEqual((self.row_of(data, 2022)['count'], self.row_of(data, 2022)['amount']), (1, '2.00'))
        names = {m['member']['first_name'] for m in data['subscriptions'][0]['memberships']}
        self.assertEqual(names, {'Franz', 'Hans'})

    def test_boundary_days_are_inclusive(self):
        sub = self.sub(activation_date=D(2022, 1, 1))
        self.membership(sub, self.member, D(2022, 1, 1), D(2023, 3, 31))
        for day in (D(2021, 12, 31), D(2022, 1, 1), D(2023, 3, 31), D(2023, 4, 1)):
            self.work(self.member, day)
        data = self.history()
        self.assertEqual(self.row_of(data, 2022)['count'], 1)
        self.assertEqual(self.row_of(data, 2023)['count'], 1)

    def test_late_evening_counts_in_local_time(self):
        sub = self.sub(activation_date=D(2022, 1, 1))
        self.membership(sub, self.member, D(2022, 1, 1), D(2022, 6, 30))
        self.work(self.member, datetime.datetime(2022, 6, 30, 23, 30, tzinfo=ZURICH))  # 21:30 UTC, aber noch der 30.6. in Ortszeit
        self.work(self.member, datetime.datetime(2022, 12, 31, 23, 30, tzinfo=ZURICH))  # nach dem Fenster
        data = self.history()
        self.assertEqual(self.row_of(data, 2022)['count'], 1)

    def test_year_is_local_year(self):
        sub = self.sub(activation_date=D(2021, 1, 1))
        self.membership(sub, self.member, D(2021, 1, 1))
        self.work(self.member, datetime.datetime(2022, 1, 1, 0, 30, tzinfo=ZURICH))  # 31.12.2021 in UTC
        data = self.history()
        self.assertEqual((self.row_of(data, 2021)['count'], self.row_of(data, 2022)['count']), (0, 1))

    def test_pending_membership_does_not_count(self):
        sub = self.sub(activation_date=D(2022, 1, 1))
        self.membership(sub, self.member, None)
        self.work(self.member, D(2022, 5, 1))
        self.assertEqual(self.row_of(self.history(), 2022)['count'], 0)

    def test_overlapping_memberships_are_counted_once_per_year(self):
        a = self.sub(activation_date=D(2022, 1, 1))
        b = self.sub(activation_date=D(2022, 6, 1))
        self.membership(a, self.member, D(2022, 1, 1), D(2022, 7, 31))
        self.membership(b, self.member, D(2022, 6, 1))
        self.work(self.member, D(2022, 6, 15), 2)  # in beiden Fenstern
        self.work(self.member, D(2022, 3, 1))  # nur a
        row = self.row_of(self.history(), 2022)
        self.assertEqual((row['count'], row['amount']), (2, '3.00'))
        self.assertEqual({s['subscription_id']: s['count'] for s in row['subscriptions']}, {a.id: 2, b.id: 1})

    def test_amounts_have_no_float_residue(self):
        sub = self.sub(activation_date=D(2022, 1, 1))
        self.membership(sub, self.member, D(2022, 1, 1))
        for _ in range(3):
            self.work(self.member, D(2022, 5, 1), 0.1)
        self.assertEqual(self.row_of(self.history(), 2022)['amount'], '0.30')

    def test_no_email_or_address_of_members(self):
        sub = self.sub(activation_date=D(2022, 1, 1))
        self.primary(sub, self.member)
        self.membership(sub, self.member, D(2022, 1, 1))
        data = self.history()
        for person in (data['subscriptions'][0]['primary_member'], data['subscriptions'][0]['memberships'][0]['member']):
            self.assertEqual(set(person), {'id', 'first_name', 'last_name'})

    def test_trial_type_with_trial_days(self):
        trial = SubscriptionType.objects.create(
            name='Probe 30', bundle=self.regular.bundle, required_assignments=2, price=10, trial_days=30)
        sub = self.sub(activation_date=D(2022, 1, 1))
        self.membership(sub, self.member, D(2022, 1, 1))
        SubscriptionPart.objects.create(subscription=sub, type=trial, activation_date=D(2022, 1, 1))
        part_type = self.history()['subscriptions'][0]['parts'][0]['type']
        self.assertEqual((part_type['required_assignments'], part_type['trial_days']), (2.0, 30))
        regular_sub = self.sub(activation_date=D(2022, 1, 1))
        SubscriptionPart.objects.create(subscription=regular_sub, type=trial, activation_date=D(2022, 1, 1))
        part_type = self.get(f'/api/subscriptions/{regular_sub.id}').json()['parts'][0]['type']
        self.assertEqual((part_type['required_assignments'], part_type['trial_days']), (2.0, 30))

    def test_parts_with_type(self):
        sub = self.sub(activation_date=D(2022, 1, 1))
        self.membership(sub, self.member, D(2022, 1, 1))
        created = SubscriptionPart.objects.create(subscription=sub, type=self.regular, activation_date=D(2022, 1, 1))
        part = self.history()['subscriptions'][0]['parts'][0]
        self.assertEqual(part['id'], created.id)
        self.assertEqual(part['id'], self.get(f'/api/subscriptions/{sub.id}').json()['parts'][0]['id'])
        self.assertEqual(part['type'], {'id': self.regular.id, 'name': 'Gemüse', 'category': 'Gemüse',
                                        'bundle_name': 'Paket', 'required_assignments': 4.0, 'trial_days': 0})

    def test_future_subscription_with_unactivated_part(self):
        sub = self.sub(start_date=D(2027, 1, 1))
        self.membership(sub, self.member, None)
        SubscriptionPart.objects.create(subscription=sub, type=self.regular)
        item = self.history()['subscriptions'][0]
        self.assertEqual((item['id'], item['start_date'], item['activation_date']), (sub.id, '2027-01-01', None))
        self.assertEqual([(p['activation_date'], p['deactivation_date']) for p in item['parts']], [(None, None)])

    def test_future_part_in_active_subscription_sorted_last(self):
        sub = self.sub(activation_date=D(2022, 1, 1))
        self.membership(sub, self.member, D(2022, 1, 1))
        future = SubscriptionPart.objects.create(
            subscription=sub, type=self.trial, activation_date=D(2027, 1, 1), cancellation_date=D(2026, 12, 1),
            deactivation_date=D(2027, 12, 31))
        SubscriptionPart.objects.create(subscription=sub, type=self.regular, activation_date=D(2022, 1, 1))
        waiting = SubscriptionPart.objects.create(subscription=sub, type=self.trial)
        parts = self.history()['subscriptions'][0]['parts']
        self.assertEqual([p['activation_date'] for p in parts], ['2022-01-01', '2027-01-01', None])
        self.assertEqual(parts[1]['deactivation_date'], '2027-12-31')
        self.assertEqual(parts[2]['type']['id'], waiting.type_id)
        self.assertEqual(future.type_id, parts[1]['type']['id'])
        for part in parts:
            self.assertEqual(set(part), {'id', 'type', 'activation_date', 'cancellation_date', 'deactivation_date'})

    def test_query_count_does_not_grow_with_assignments(self):
        sub = self.sub(activation_date=D(2022, 1, 1))
        self.membership(sub, self.member, D(2022, 1, 1))
        self.work(self.member, D(2022, 5, 1))
        with CaptureQueriesContext(connection) as few:
            self.history()
        for day in range(2, 20):
            self.work(self.member, D(2022, 5, day))
        with CaptureQueriesContext(connection) as many:
            self.history()
        self.assertEqual(len(few), len(many))

    def test_business_year_is_calendar_year(self):
        self.assertEqual(settings.BUSINESS_YEAR_START, {'day': 1, 'month': 1})


class WorkHistoryOpenApiTest(WorkHistoryBase):
    def setUp(self):
        self.spec = self.get('/api/openapi.json', token=None).json()
        self.operation = self.spec['paths']['/api/members/{id}/work-history']['get']

    def test_path_description_explains_counting(self):
        text = self.operation['description']
        for phrase in ('inklusive', 'Zeitzone', 'Mitbezüger', 'genau einmal', 'Absenzen und Zuschläge', 'Geschäftsjahr'):
            self.assertIn(phrase, text)
        self.assertTrue({'200', '401', '404'} <= set(self.operation['responses']))
        self.assertIn('example', self.operation['responses']['200']['content']['application/json'])

    def test_every_field_is_described(self):
        schemas = self.spec['components']['schemas']
        for name in ('WorkHistoryOut', 'HistorySubscriptionOut', 'MembershipOut', 'MemberRefOut', 'AssignmentYearOut',
                     'AssignmentSubscriptionOut', 'PartOut', 'PartTypeOut'):
            for field, definition in schemas[name]['properties'].items():
                self.assertTrue(definition.get('description'), f'{name}.{field}')
        for field in ('required_assignments', 'trial_days'):
            self.assertTrue(schemas['PartTypeOut']['properties'][field]['description'])
        self.assertIn('CHF', schemas['ShareOut']['properties']['value']['description'])
        self.assertIn('Gleitkommazahl', self.spec['info']['description'])

    def test_part_period_is_described(self):
        schemas = self.spec['components']['schemas']
        part = schemas['PartOut']['properties']
        self.assertIn('start_date', part['activation_date']['description'])
        for phrase in ('deactivation_date', 'end_date', 'offen'):
            self.assertIn(phrase, part['deactivation_date']['description'])
        for name in ('HistorySubscriptionOut', 'SubscriptionOut'):
            props = schemas[name]['properties']
            self.assertIn('Wunsch', props['start_date']['description'])
            self.assertIn('Kündigung', props['end_date']['description'])
        self.assertNotIn('start_date', schemas['PartOut']['properties'])
        self.assertNotIn('end_date', schemas['PartOut']['properties'])
