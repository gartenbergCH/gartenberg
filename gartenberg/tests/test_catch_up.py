import datetime
import re
from unittest import mock

from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Permission
from django.db import connection
from django.test import SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from juntagrico.entity.depot import Depot
from juntagrico.entity.jobs import ActivityArea, Assignment, JobType, RecuringJob
from juntagrico.entity.location import Location
from juntagrico.entity.member import Member
from juntagrico.entity.subs import Subscription, SubscriptionPart
from juntagrico.entity.subtypes import SubscriptionBundle, SubscriptionCategory, SubscriptionType
from juntagrico.util.temporal import get_business_year

from gartenberg.catch_up import available_years, catch_up_status, running_subscriptions, subscriptions_to_catch_up

URL = '/manage/assignments/catch-up'
YEAR = get_business_year()


class CatchUpStatusTest(SimpleTestCase):
    def test_status(self):
        for done, expected in ((5, 'done'), (6, 'done'), (4.5, 'caught-up'), (1, 'caught-up'), (0.5, 'open'), (0, 'open')):
            with self.subTest(done=done):
                self.assertEqual(catch_up_status(done, required=5, catch_up=1)['key'], expected)


@override_settings(STORAGES={
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class CatchUpTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        location = Location.objects.create(name='Hof')
        cls.depot = Depot.objects.create(name='Hofdepot', weekday=2, location=location)
        vegetables = SubscriptionBundle.objects.create(
            long_name='Gemüse', category=SubscriptionCategory.objects.create(name='Gemüse'),
        )
        cls.half = SubscriptionType.objects.create(name='Halb', bundle=vegetables, required_assignments=4, price=100)
        cls.bundle = SubscriptionBundle.objects.create(long_name='Einsatz nachholen')
        cls.one = SubscriptionType.objects.create(name='1 Einsatz', bundle=cls.bundle, required_assignments=1, price=0)
        cls.job_type = JobType.objects.create(
            name='Jäten', activityarea=ActivityArea.objects.create(name='Anbau'), default_duration=2, location=location,
        )
        cls.anna = cls.member('Anna')
        cls.sub = cls.subscription(cls.anna)
        cls.admin = cls.member('Karin').user
        cls.admin.is_superuser = True
        cls.admin.save()

    @staticmethod
    def member(first_name):
        return Member.objects.create(
            first_name=first_name, last_name='Muster', email=f'{first_name.lower()}@e2e-test.local',
            addr_street='Weg 1', addr_zipcode='5000', addr_location='Aarau', phone='079 111 11 11', confirmed=True,
        )

    @classmethod
    def subscription(cls, *members, start=datetime.date(YEAR - 3, 1, 1)):
        subscription = Subscription.objects.create(depot=cls.depot, activation_date=start, start_date=start)
        SubscriptionPart.objects.create(subscription=subscription, type=cls.half, activation_date=start)
        for member in members:
            member.join_subscription(subscription, member == members[0])
        subscription.subscriptionmembership_set.update(join_date=start)
        return Subscription.objects.get(pk=subscription.pk)

    def catch_up(self, start, end, subscription=None):
        return SubscriptionPart.objects.create(
            subscription=subscription or self.sub, type=self.one, activation_date=start,
            cancellation_date=start and end and min(start, datetime.date.today()), deactivation_date=end,
        )

    def whole_year(self, year=YEAR, subscription=None):
        return self.catch_up(datetime.date(year, 1, 1), datetime.date(year, 12, 31), subscription)

    def assignment(self, member, time, amount=1):
        job = RecuringJob.objects.create(type=self.job_type, slots=4, time=time)
        return Assignment.objects.create(job=job, member=member, amount=amount)

    def user_with(self, *codenames):
        user = self.member('Lea').user
        user.user_permissions.set(Permission.objects.filter(codename__in=codenames))
        return user

    def counts(self, year):
        return {s.pk: s.catch_up_count for s in subscriptions_to_catch_up(year)}

    def page(self, query='', user=None):
        self.client.force_login(user or self.admin)
        return self.client.get(URL + query)


class CatchUpQueryTest(CatchUpTestCase):
    def test_whole_year_parts_are_counted_in_their_year(self):
        self.whole_year()
        self.whole_year()
        self.assertEqual(self.counts(YEAR), {self.sub.pk: 2})
        self.assertEqual(self.counts(YEAR + 1), {})

    def test_part_activated_in_december_counts_only_for_next_year(self):
        self.catch_up(datetime.date(YEAR - 1, 12, 26), datetime.date(YEAR, 12, 31))
        self.assertEqual(self.counts(YEAR - 1), {})
        self.assertEqual(self.counts(YEAR), {self.sub.pk: 1})
        self.assertEqual(available_years(), [YEAR])

    def test_part_without_end_counts_every_year(self):
        self.catch_up(datetime.date(YEAR - 1, 1, 1), None)
        self.assertEqual(self.counts(YEAR - 2), {})
        self.assertEqual(self.counts(YEAR - 1), {self.sub.pk: 1})
        self.assertEqual(self.counts(YEAR), {self.sub.pk: 1})
        # Offene Bestandteile allein bieten das nächste Jahr nicht an
        self.assertEqual(available_years(), [YEAR - 1, YEAR])

    def test_part_without_activation_or_duration_is_ignored(self):
        self.catch_up(None, None)
        self.catch_up(datetime.date(YEAR, 1, 1), datetime.date(YEAR, 1, 1))
        self.assertEqual(self.counts(YEAR), {})

    def test_years(self):
        self.assertEqual(available_years(), [YEAR])
        self.whole_year(YEAR - 2)
        self.assertEqual(available_years(), [YEAR - 2, YEAR - 1, YEAR])
        self.whole_year(YEAR + 1)
        self.assertEqual(available_years(), [YEAR - 2, YEAR - 1, YEAR, YEAR + 1])

    def test_only_future_parts_still_offer_current_year(self):
        self.whole_year(YEAR + 1)
        self.assertEqual(available_years(), [YEAR, YEAR + 1])

    def test_sums_are_not_multiplied(self):
        beat = self.member('Beat')
        subscription = self.subscription(self.member('Berta'), beat)
        self.whole_year(YEAR - 1, subscription)
        self.whole_year(YEAR - 1, subscription)
        for month in (3, 5, 7):
            self.assignment(beat, datetime.datetime(YEAR - 1, month, 1, 9, tzinfo=datetime.UTC))
        self.assignment(subscription.primary_member, datetime.datetime(YEAR - 1, 8, 1, 9, tzinfo=datetime.UTC), 0.5)
        result = subscriptions_to_catch_up(YEAR - 1).get()
        self.assertEqual(
            (result.catch_up_count, result.required_assignments, result.assignment_count, result.planned_assignment_count),
            (2, 6, 3.5, 0),
        )

    def test_later_assignments_are_planned_not_done(self):
        # Festes Datum, damit «morgen» immer im selben Jahr liegt
        today = datetime.date(YEAR, 6, 15)
        self.whole_year()
        for day in (14, 15, 16):
            self.assignment(self.anna, timezone.make_aware(datetime.datetime(YEAR, 6, day, 9)))
        with mock.patch('gartenberg.catch_up.datetime', wraps=datetime) as patched:
            patched.date.today.return_value = today
            result = subscriptions_to_catch_up(YEAR).get()
        self.assertEqual((result.assignment_count, result.planned_assignment_count), (2, 1))

    def test_future_year_has_nothing_done(self):
        self.whole_year(YEAR + 1)
        self.assignment(self.anna, datetime.datetime(YEAR + 1, 3, 1, 9, tzinfo=datetime.UTC))
        result = subscriptions_to_catch_up(YEAR + 1).get()
        self.assertEqual((result.assignment_count, result.planned_assignment_count), (0, 1))


class CatchUpPageTest(CatchUpTestCase):
    def test_access(self):
        self.assertEqual(self.page(user=self.anna.user).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(URL).status_code, 302)

    def test_read_only_user_sees_overview_without_form_and_links(self):
        self.whole_year()
        response = self.page(user=self.user_with('view_assignment'))
        self.assertContains(response, 'Anna Muster')
        self.assertNotContains(response, f'/manage/account/{self.anna.pk}"')
        self.assertNotContains(response, 'catch-up-form')
        self.assertNotContains(response, 'catch-up-missing-type')

    def test_row_with_members_linked_to_account(self):
        beat = self.member('Beat')
        subscription = self.subscription(self.member('Berta'), beat)
        self.whole_year(subscription=subscription)
        content = self.page().content.decode()
        self.assertEqual(content.count('data-subscription-id='), 1)
        row = re.search(r'<tr data-subscription-id.*?</tr>', content, re.S)[0]
        for member in (subscription.primary_member, beat):
            self.assertIn(f'href="/manage/account/{member.pk}"', row)
        self.assertIn('co-member', row)
        self.assertIn('data-status="open"', row)
        self.assertRegex(row, r'class="catch-up-count">1<')
        self.assertRegex(row, r'class="catch-up-required">5<')
        self.assertIn('catch-up-legend', content)

    def test_deactivated_subscription_stays_visible(self):
        last = datetime.date(YEAR - 1, 12, 31)
        self.whole_year(YEAR - 1)
        self.sub.cancellation_date = self.sub.deactivation_date = last
        self.sub.save()
        self.assertContains(self.page(f'?year={YEAR - 1}'), f'data-subscription-id="{self.sub.pk}"')

    def test_year_selection(self):
        self.whole_year(YEAR - 1)
        for query, expected in (('', YEAR), (f'?year={YEAR - 1}', YEAR - 1), ('?year=abc', YEAR), ('?year=1900', YEAR),
                                (f'?year={YEAR + 1}', YEAR)):
            with self.subTest(query=query):
                response = self.page(query)
                self.assertEqual(response.context['year'], expected)
                self.assertContains(response, f'<option value="{expected}" selected>{expected}</option>')

    def test_current_year_stays_selected_when_next_year_is_offered(self):
        self.whole_year(YEAR + 1)
        response = self.page()
        self.assertEqual(response.context['years'], [YEAR, YEAR + 1])
        self.assertContains(response, f'<option value="{YEAR}" selected>{YEAR}</option>')
        self.assertContains(response, f'<option value="{YEAR + 1}">{YEAR + 1}</option>')

    def test_empty(self):
        self.assertContains(self.page(), 'muss niemand Arbeitseinsätze nachholen')

    def test_menu(self):
        content = self.page().content.decode()
        self.assertRegex(content, r'<div class="collapse show" id="assman">')
        self.assertIn('href="/manage/assignments"', content)
        self.assertIn(f'menu-catch-up" href="{URL}"', content)
        self.client.force_login(self.anna.user)
        self.assertNotContains(self.client.get('/', follow=True), 'menu-catch-up')

    def test_query_count_is_constant(self):
        def add(names):
            for name in names:
                self.whole_year(subscription=self.subscription(self.member(name), self.member(name + 'Co')))

        def queries():
            with CaptureQueriesContext(connection) as context:
                self.assertEqual(self.client.get(URL).status_code, 200)
            # juntagrico bis 2.1.3 prüft das Impersonate-Recht pro angezeigter Person; mit dem Release, das
            # https://github.com/juntagrico/juntagrico/pull/1033 enthält, kann die Ausnahme weg
            return len([q for q in context.captured_queries if 'impersonators' not in q['sql']])

        add('AB')
        self.page()  # Sitzung und Caches füllen
        few = queries()
        add('CDEFGHIJ')
        self.assertEqual(queries(), few)


class CatchUpAddTest(CatchUpTestCase):
    def add(self, member=None, year=YEAR + 1, amount=1, user=None):
        self.client.force_login(user or self.admin)
        member = member or self.anna
        return self.client.post(URL, {'member': getattr(member, 'pk', member), 'year': year, 'amount': amount}, follow=True)

    def parts(self):
        return SubscriptionPart.objects.filter(type=self.one)

    def required(self, year):
        start, end = datetime.date(year, 1, 1), datetime.date(year, 12, 31)
        return Subscription.objects.annotate_required_assignments(start, end).get(pk=self.sub.pk).required_assignments

    def assertRejected(self, response, text):
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, text)
        self.assertFalse(self.parts().exists())

    def test_add_for_next_year(self):
        response = self.add(amount=2)
        self.assertRedirects(response, f'{URL}?year={YEAR + 1}')
        self.assertContains(response, f'Anna Muster: 2 Einsätze zum Nachholen für {YEAR + 1} eingetragen, insgesamt 2.')
        self.assertNotContains(response, 'nur anteilig')
        self.assertEqual(self.counts(YEAR + 1), {self.sub.pk: 2})
        for part in self.parts():
            self.assertEqual(
                (part.subscription_id, part.activation_date, part.cancellation_date, part.deactivation_date),
                (self.sub.pk, datetime.date(YEAR + 1, 1, 1), datetime.date.today(), datetime.date(YEAR + 1, 12, 31)),
            )
        self.assertEqual([self.required(year) for year in (YEAR, YEAR + 1, YEAR + 2)], [4, 6, 4])
        self.assertEqual(LogEntry.objects.filter(user=self.admin).count(), 2)
        self.sub.refresh_from_db()
        self.assertIsNone(self.sub.cancellation_date)

    def test_add_further_in_current_year(self):
        self.whole_year()
        self.assertContains(self.add(year=YEAR), f'1 Einsatz zum Nachholen für {YEAR} eingetragen, insgesamt 2.')

    def test_co_member_shares_subscription(self):
        beat = self.member('Beat')
        subscription = self.subscription(self.member('Berta'), beat)
        self.add(beat)
        self.assertEqual(self.parts().get().subscription_id, subscription.pk)

    def test_subscription_starting_during_the_year(self):
        start = datetime.date(YEAR + 1, 7, 1)
        cora = self.member('Cora')
        self.subscription(cora, start=start)
        self.assertContains(self.add(cora), 'nur anteilig')
        self.assertEqual(self.parts().get().activation_date, start)

    def test_invalid_input(self):
        for kwargs in ({'amount': 0}, {'amount': 11}, {'member': ''}, {'member': 999999}, {'year': YEAR - 1}, {'year': YEAR + 2}):
            with self.subTest(**kwargs):
                if kwargs.get('member') == '':
                    self.client.force_login(self.admin)
                    response = self.client.post(URL, {'year': YEAR, 'amount': 1})
                else:
                    response = self.add(**kwargs)
                self.assertRejected(response, 'invalid-feedback')

    def test_without_subscription(self):
        self.assertRejected(self.add(self.member('Dora')), f'hat {YEAR + 1} kein laufendes, aktiviertes Abo')

    def test_subscription_ending_before_the_year(self):
        end = datetime.date(YEAR, 12, 31)
        for field in ('deactivation_date', 'end_date'):
            with self.subTest(field=field):
                Subscription.objects.filter(pk=self.sub.pk).update(
                    **{'cancellation_date': datetime.date(YEAR, 1, 1), 'deactivation_date': None, 'end_date': None, field: end})
                self.assertRejected(self.add(), f'hat {YEAR + 1} kein laufendes, aktiviertes Abo')

    def test_several_subscriptions(self):
        # juntagrico lässt pro Person nur ein Abo gleichzeitig zu; zwei im selben Jahr entstehen durch einen Wechsel
        change = datetime.date(YEAR + 1, 6, 30)
        self.sub.cancellation_date, self.sub.deactivation_date = datetime.date(YEAR, 1, 1), change
        self.sub.save()
        self.subscription(self.anna, start=change + datetime.timedelta(days=1))
        self.assertRejected(self.add(), 'mehrere Abos. Bitte den Bestandteil «Einsatz nachholen» in der Datenverwaltung')

    def test_change_of_subscription_in_current_year(self):
        # Festes Datum in der Jahresmitte: der Wechsel liegt so immer im laufenden Jahr und vor «heute»
        today, end = datetime.date(YEAR, 6, 15), datetime.date(YEAR, 3, 31)
        self.sub.cancellation_date, self.sub.deactivation_date = datetime.date(YEAR, 1, 1), end
        self.sub.save()

        def subscriptions():
            with mock.patch('gartenberg.catch_up.datetime', wraps=datetime) as patched:
                patched.date.today.return_value = today
                return [(sub.pk, period) for sub, period in running_subscriptions(self.anna, YEAR)]

        self.assertEqual(subscriptions(), [], 'das beendete Abo zählt nicht mehr')
        new_start = end + datetime.timedelta(days=1)
        new = self.subscription(self.anna, start=new_start)
        self.assertEqual(subscriptions(), [(new.pk, (new_start, datetime.date(YEAR, 12, 31)))])

    def test_all_or_nothing(self):
        # Der zweite Protokolleintrag schlägt fehl, nachdem beide Bestandteile gespeichert sind
        with mock.patch('gartenberg.catch_up.LogEntry.objects.create', side_effect=[None, RuntimeError]) as create:
            with self.assertRaises(RuntimeError):
                self.add(amount=2)
        self.assertEqual(create.call_count, 2)
        self.assertFalse(self.parts().exists())

    def test_permission_required(self):
        response = self.add(user=self.user_with('view_assignment'))
        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.parts().exists())

    def test_missing_or_ambiguous_type(self):
        SubscriptionType.objects.create(name='1 Einsatz B', bundle=self.bundle, required_assignments=1, price=0)
        self.assertRejected(self.add(), 'catch-up-missing-type')
        SubscriptionType.objects.filter(bundle=self.bundle).delete()
        self.bundle.delete()
        self.assertContains(self.page(), 'catch-up-missing-type')
