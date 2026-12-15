import datetime

from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from juntagrico.entity.depot import Depot
from juntagrico.entity.location import Location
from juntagrico.entity.member import Member, Share
from juntagrico.entity.subs import Subscription, SubscriptionPart
from juntagrico.entity.subtypes import SubscriptionBundle, SubscriptionType
from juntagrico_billing.models.bill import Bill, BusinessYear

from gartenberg.models import ApiAccessLog, ApiToken, create_api_token

D = datetime.date


class ApiTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.member = Member.objects.create(
            first_name='Franz', last_name='Muster', email='franz@e2e-test.local',
            addr_street='x 1', addr_zipcode='5000', addr_location='Aarau', phone='1', confirmed=True)
        cls.token = ApiToken.objects.get().token

    def get(self, url, token=True):
        headers = {'HTTP_AUTHORIZATION': f'Bearer {self.token}'} if token is True else (
            {'HTTP_AUTHORIZATION': f'Bearer {token}'} if token else {})
        return self.client.get(url, **headers)


class TokenTest(ApiTestBase):
    def test_token_created_after_migrate(self):
        self.assertEqual(ApiToken.objects.count(), 1)
        self.assertGreaterEqual(len(self.token), 32)

    def test_token_unchanged_on_repeated_migrate(self):
        class Sender:
            name = 'gartenberg'
        create_api_token(Sender)
        self.assertEqual(list(ApiToken.objects.values_list('token', flat=True)), [self.token])

    def test_missing_token_is_401(self):
        self.assertEqual(self.get('/api/shares/1', token=None).status_code, 401)

    def test_wrong_token_is_401(self):
        self.assertEqual(self.get('/api/shares/1', token='falsch').status_code, 401)

    def test_unknown_id_with_valid_token_is_404(self):
        for path in ('shares', 'subscriptions', 'bills'):
            self.assertEqual(self.get(f'/api/{path}/999999').status_code, 404)

    def test_openapi_is_public(self):
        response = self.get('/api/openapi.json', token=None)
        self.assertEqual(response.status_code, 200)
        spec = response.json()
        self.assertIn('/api/shares/{id}', spec['paths'])
        self.assertIn('/api/subscriptions/{id}', spec['paths'])
        self.assertIn('/api/bills/{id}', spec['paths'])
        for path in ('shares', 'subscriptions', 'bills'):
            responses = spec['paths'][f'/api/{path}/{{id}}']['get']['responses']
            self.assertTrue({'200', '401', '404'} <= set(responses))
        self.assertEqual(spec['components']['securitySchemes']['BearerAuth']['scheme'], 'bearer')

    def test_docs_ui_disabled(self):
        self.assertEqual(self.get('/api/docs', token=None).status_code, 404)

    def _login(self, email, **flags):
        member = Member.objects.create(
            first_name='Ad', last_name='Min', email=email, addr_street='x 1', addr_zipcode='5000',
            addr_location='Aarau', phone='1', confirmed=True)
        User.objects.filter(pk=member.user.pk).update(**flags)
        self.client.logout()
        self.client.force_login(User.objects.get(pk=member.user.pk))

    # Admin-Seiten ziehen Assets über {% static %}; ohne collectstatic-Manifest sonst ValueError.
    @override_settings(STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    })
    def test_admin_shows_token_only_to_superuser(self):
        self._login('staff@e2e-test.local', is_staff=True)
        self.assertNotEqual(self.client.get('/admin/gartenberg/apitoken/').status_code, 200)
        self._login('root@e2e-test.local', is_staff=True, is_superuser=True)
        response = self.client.get('/admin/gartenberg/apitoken/')
        self.assertContains(response, self.token)
        self.assertEqual(self.client.get('/admin/gartenberg/apitoken/add/').status_code, 403)


class AccessLogTest(ApiTestBase):
    def test_logs_success_and_failures_without_token(self):
        self.get('/api/shares/999999')
        self.get('/api/shares/1', token='falsch')
        self.get('/api/shares/abc')
        logs = ApiAccessLog.objects.order_by('id')
        self.assertEqual([(log.method, log.path, log.status) for log in logs], [
            ('GET', '/api/shares/999999', 404), ('GET', '/api/shares/1', 401), ('GET', '/api/shares/abc', 422)])
        self.assertEqual(logs[0].ip, '127.0.0.1')
        for log in logs:
            self.assertNotIn(self.token, str(log.__dict__))

    def test_uses_last_forwarded_for_hop(self):
        self.client.get('/api/shares/1', HTTP_X_FORWARDED_FOR='1.2.3.4, 203.0.113.9')
        self.assertEqual(ApiAccessLog.objects.get().ip, '203.0.113.9')

    def test_entries_older_than_retention_are_pruned(self):
        old = ApiAccessLog.record('GET', '/api/bills/1', 200, None)
        recent = ApiAccessLog.record('GET', '/api/bills/2', 200, None)
        now = timezone.now()
        ApiAccessLog.objects.filter(pk=old.pk).update(timestamp=now - datetime.timedelta(days=91))
        ApiAccessLog.objects.filter(pk=recent.pk).update(timestamp=now - datetime.timedelta(days=89))
        self.get('/api/bills/999999')
        paths = set(ApiAccessLog.objects.values_list('path', flat=True))
        self.assertEqual(paths, {'/api/bills/2', '/api/bills/999999'})

    def test_responses_are_not_cached(self):
        for response in (self.get('/api/shares/999999'), self.get('/api/shares/1', token=None)):
            self.assertIn('no-store', response['Cache-Control'])
            self.assertIn('private', response['Cache-Control'])


def member_json(member):
    return {'id': member.id, 'first_name': member.first_name, 'last_name': member.last_name, 'email': member.email}


class ShareApiTest(ApiTestBase):
    def test_all_dates(self):
        share = Share.objects.create(
            member=self.member, paid_date=D(2026, 1, 1), cancelled_date=D(2026, 2, 1),
            termination_date=D(2026, 12, 31), payback_date=D(2027, 1, 15), notes='Rückfrage offen')
        response = self.get(f'/api/shares/{share.id}')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            'id': share.id, 'paid_date': '2026-01-01', 'cancelled_date': '2026-02-01',
            'termination_date': '2026-12-31', 'payback_date': '2027-01-15',
            'notes': 'Rückfrage offen', 'member': member_json(self.member)})

    def test_not_cancelled(self):
        share = Share.objects.create(member=self.member, paid_date=D(2026, 1, 1))
        data = self.get(f'/api/shares/{share.id}').json()
        self.assertEqual(data['paid_date'], '2026-01-01')
        self.assertIsNone(data['cancelled_date'])
        self.assertIsNone(data['termination_date'])
        self.assertIsNone(data['payback_date'])
        self.assertEqual(data['notes'], '')


class SubscriptionTestBase(ApiTestBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.depot = Depot.objects.create(name='Aarau', weekday=2, location=Location.objects.create(name='Hof'))
        cls.year = BusinessYear.objects.create(name='2026', start_date=D(2026, 1, 1), end_date=D(2026, 12, 31))
        bundle = SubscriptionBundle.objects.create(long_name='Paket')
        cls.trial = SubscriptionType.objects.create(
            name='Probeabo', bundle=bundle, required_assignments=0, price=10)
        cls.regular = SubscriptionType.objects.create(
            name='Gemüse', bundle=bundle, required_assignments=4, price=100)

    def sub(self, primary_member=None, **kwargs):
        kwargs.setdefault('start_date', kwargs.get('activation_date') or D(2026, 3, 1))
        sub = Subscription.objects.create(depot=self.depot, **kwargs)
        if primary_member:
            # juntagrico verlangt, dass der Hauptbezüger auch Bezüger des Abos ist
            primary_member.join_subscription(sub, True)
            sub.refresh_from_db()
        return sub

    def bill(self, member=None, **kwargs):
        kwargs.setdefault('bill_date', D(2026, 9, 1))
        return Bill.objects.create(
            business_year=self.year, member=member or self.member, booking_date=D(2026, 9, 1), **kwargs)


class SubscriptionApiTest(SubscriptionTestBase):
    def test_active(self):
        sub = self.sub(activation_date=D(2026, 3, 1))
        self.assertEqual(self.get(f'/api/subscriptions/{sub.id}').json(), {
            'id': sub.id, 'activation_date': '2026-03-01', 'cancellation_date': None, 'deactivation_date': None,
            'end_date': None, 'notes': '', 'primary_member': None, 'parts': [], 'bills': []})

    def test_cancelled_and_deactivated(self):
        sub = self.sub(activation_date=D(2026, 3, 1), cancellation_date=D(2026, 5, 1),
                       deactivation_date=D(2026, 6, 30), end_date=D(2026, 6, 30))
        data = self.get(f'/api/subscriptions/{sub.id}').json()
        self.assertEqual(data['cancellation_date'], '2026-05-01')
        self.assertEqual(data['deactivation_date'], '2026-06-30')
        self.assertEqual(data['end_date'], '2026-06-30')

    def test_primary_member_and_notes(self):
        sub = self.sub(activation_date=D(2026, 3, 1), primary_member=self.member, notes='Kündigung per Mail')
        data = self.get(f'/api/subscriptions/{sub.id}').json()
        self.assertEqual(data['primary_member'], member_json(self.member))
        self.assertEqual(data['notes'], 'Kündigung per Mail')

    def test_parts_sorted_by_activation(self):
        sub = self.sub(activation_date=D(2026, 3, 1))
        SubscriptionPart.objects.create(subscription=sub, type=self.regular, activation_date=D(2026, 4, 1))
        SubscriptionPart.objects.create(
            subscription=sub, type=self.trial, activation_date=D(2026, 3, 1), cancellation_date=D(2026, 3, 20),
            deactivation_date=D(2026, 3, 31))
        parts = self.get(f'/api/subscriptions/{sub.id}').json()['parts']
        self.assertEqual(parts, [
            {'type': {'id': self.trial.id, 'name': 'Probeabo'}, 'activation_date': '2026-03-01',
             'cancellation_date': '2026-03-20', 'deactivation_date': '2026-03-31'},
            {'type': {'id': self.regular.id, 'name': 'Gemüse'}, 'activation_date': '2026-04-01',
             'cancellation_date': None, 'deactivation_date': None}])

    def test_bills_of_primary_member_only(self):
        other = Member.objects.create(
            first_name='Eva', last_name='Muster', email='eva@e2e-test.local', addr_street='x 1',
            addr_zipcode='5000', addr_location='Aarau', phone='1', confirmed=True)
        sub = self.sub(activation_date=D(2026, 3, 1), primary_member=self.member)
        late = self.bill(amount=10, bill_date=D(2026, 10, 1))
        early = self.bill(amount=120.5, paid=True, bill_date=D(2026, 9, 1))
        self.bill(member=other, amount=5)
        bills = self.get(f'/api/subscriptions/{sub.id}').json()['bills']
        self.assertEqual(bills, [
            {'id': early.id, 'date': '2026-09-01', 'paid': True, 'amount': 120.5, 'member_id': self.member.id},
            {'id': late.id, 'date': '2026-10-01', 'paid': False, 'amount': 10.0, 'member_id': self.member.id}])

    def test_no_primary_member_has_no_bills(self):
        self.bill(amount=10)
        sub = self.sub(activation_date=D(2026, 3, 1))
        self.assertEqual(self.get(f'/api/subscriptions/{sub.id}').json()['bills'], [])


class BillApiTest(SubscriptionTestBase):
    def test_paid(self):
        bill = self.bill(amount=120.5, paid=True, bill_date=D(2026, 11, 2))
        self.assertEqual(self.get(f'/api/bills/{bill.id}').json(), {
            'id': bill.id, 'date': '2026-11-02', 'paid': True, 'amount': 120.5, 'member_id': self.member.id})

    def test_open(self):
        bill = self.bill(amount=10)
        self.assertIs(self.get(f'/api/bills/{bill.id}').json()['paid'], False)


class ListTest(SubscriptionTestBase):
    def ids(self, url):
        response = self.get(url)
        self.assertEqual(response.status_code, 200, response.content)
        return [item['id'] for item in response.json()['items']]

    def test_requires_filter(self):
        for path in ('subscriptions', 'shares', 'bills'):
            self.assertEqual(self.get(f'/api/{path}').status_code, 422)

    def test_requires_token(self):
        for path in ('subscriptions?ids=1', 'shares?ids=1', 'bills?ids=1'):
            self.assertEqual(self.get(f'/api/{path}', token=None).status_code, 401)
            self.assertEqual(self.get(f'/api/{path}', token='falsch').status_code, 401)
        self.assertEqual(ApiAccessLog.objects.filter(status=401).count(), 6)

    def test_invalid_date_is_422(self):
        self.assertEqual(self.get('/api/subscriptions?cancelled_since=gestern').status_code, 422)

    def test_empty_result(self):
        self.assertEqual(self.get('/api/bills?paid=false').json(), {'items': [], 'count': 0})

    def test_subscriptions_cancelled_since(self):
        recent = self.sub(activation_date=D(2026, 1, 1), cancellation_date=D(2026, 11, 10))
        self.sub(activation_date=D(2026, 1, 1), cancellation_date=D(2026, 10, 1))
        self.sub(activation_date=D(2026, 1, 1))
        self.assertEqual(self.ids('/api/subscriptions?cancelled_since=2026-11-01'), [recent.id])

    def test_subscriptions_created_since(self):
        new = self.sub(activation_date=D(2026, 1, 1))
        old = self.sub(activation_date=D(2026, 1, 1))
        Subscription.objects.filter(pk=old.pk).update(creation_date=D(2020, 1, 1))
        self.assertEqual(self.ids(f'/api/subscriptions?created_since={timezone.localdate()}'), [new.id])

    def test_subscription_list_items_have_single_fields(self):
        sub = self.sub(activation_date=D(2026, 1, 1), primary_member=self.member, cancellation_date=D(2026, 11, 10))
        self.bill(amount=1)
        item = self.get('/api/subscriptions?cancelled_since=2026-11-01').json()['items'][0]
        self.assertEqual(item, self.get(f'/api/subscriptions/{sub.id}').json())

    def test_shares_cancelled_since(self):
        recent = Share.objects.create(member=self.member, cancelled_date=D(2026, 11, 10))
        Share.objects.create(member=self.member, cancelled_date=D(2026, 10, 1))
        Share.objects.create(member=self.member)
        self.assertEqual(self.ids('/api/shares?cancelled_since=2026-11-01'), [recent.id])

    def test_bills_paid_filter(self):
        self.bill(amount=1, paid=True)
        open_bill = self.bill(amount=2)
        self.assertEqual(self.ids('/api/bills?paid=false'), [open_bill.id])

    def test_bills_member_and_since(self):
        other = Member.objects.create(
            first_name='Eva', last_name='Muster', email='eva@e2e-test.local', addr_street='x 1',
            addr_zipcode='5000', addr_location='Aarau', phone='1', confirmed=True)
        self.bill(amount=1, bill_date=D(2026, 1, 1))
        wanted = self.bill(amount=2, bill_date=D(2026, 11, 2))
        self.bill(member=other, amount=3, bill_date=D(2026, 11, 2))
        self.assertEqual(self.ids(f'/api/bills?member_id={self.member.id}&since=2026-11-01'), [wanted.id])

    def test_ids_batch(self):
        subs = [self.sub(activation_date=D(2026, 1, 1)) for _ in range(3)]
        self.assertEqual(self.ids(f'/api/subscriptions?ids={subs[2].id},{subs[0].id}'), [subs[0].id, subs[2].id])

    def test_ids_unknown_are_skipped(self):
        bill = self.bill(amount=1)
        self.assertEqual(self.ids(f'/api/bills?ids={bill.id},999999'), [bill.id])

    def test_ids_combined_with_filter(self):
        paid = self.bill(amount=1, paid=True)
        open_bill = self.bill(amount=2)
        self.assertEqual(self.ids(f'/api/bills?ids={paid.id},{open_bill.id}&paid=false'), [open_bill.id])

    def test_invalid_ids_are_422(self):
        self.assertEqual(self.get('/api/bills?ids=1,abc').status_code, 422)
        self.assertEqual(self.get('/api/bills?ids=').status_code, 422)
        self.assertEqual(self.get('/api/bills?ids=1,,2').status_code, 422)
        self.assertEqual(self.get('/api/bills?ids=1,').status_code, 422)
        too_many = ','.join(str(i) for i in range(101))
        self.assertEqual(self.get(f'/api/bills?ids={too_many}').status_code, 422)
        self.assertEqual(self.get('/api/bills?ids=' + ','.join(str(i) for i in range(100))).status_code, 200)

    def test_pagination_reports_total(self):
        Bill.objects.bulk_create([
            Bill(business_year=self.year, member=self.member, bill_date=D(2026, 9, 1), booking_date=D(2026, 9, 1),
                 amount=1) for _ in range(150)])
        first = self.get('/api/bills?paid=false').json()
        self.assertEqual((len(first['items']), first['count']), (100, 150))
        second = self.get('/api/bills?paid=false&offset=100').json()
        self.assertEqual((len(second['items']), second['count']), (50, 150))
        small = self.get('/api/bills?paid=false&limit=10&offset=145').json()
        self.assertEqual((len(small['items']), small['count']), (5, 150))

    def test_limit_bounds(self):
        self.assertEqual(self.get('/api/bills?paid=false&limit=500').status_code, 200)
        self.assertEqual(self.get('/api/bills?paid=false&limit=501').status_code, 422)
        self.assertEqual(self.get('/api/bills?paid=false&offset=-1').status_code, 422)

    def test_query_count_independent_of_list_length(self):
        def build(n):
            for _ in range(n):
                member = Member.objects.create(
                    first_name='M', last_name='N', email=f'm{Member.objects.count()}@e2e-test.local',
                    addr_street='x 1', addr_zipcode='5000', addr_location='Aarau', phone='1', confirmed=True)
                self.bill(member=member, amount=1)
                sub = self.sub(activation_date=D(2026, 1, 1), primary_member=member)
                SubscriptionPart.objects.create(subscription=sub, type=self.regular, activation_date=D(2026, 1, 1))
        build(1)
        with CaptureQueriesContext(connection) as one:
            self.get('/api/subscriptions?created_since=2020-01-01')
        build(5)
        with CaptureQueriesContext(connection) as many:
            self.get('/api/subscriptions?created_since=2020-01-01')
        self.assertEqual(len(one), len(many))

    def test_openapi_describes_lists_and_new_fields(self):
        spec = self.get('/api/openapi.json', token=None).json()
        for path in ('/api/subscriptions', '/api/shares', '/api/bills'):
            self.assertIn(path, spec['paths'])
        schemas = spec['components']['schemas']
        self.assertTrue({'primary_member', 'parts', 'bills'} <= set(schemas['SubscriptionOut']['properties']))
        self.assertIn('member', schemas['ShareOut']['properties'])
