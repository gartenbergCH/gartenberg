import datetime

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.utils import timezone
from juntagrico.entity.depot import Depot
from juntagrico.entity.location import Location
from juntagrico.entity.member import Member, Share
from juntagrico.entity.subs import Subscription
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


class ShareApiTest(ApiTestBase):
    def test_all_dates(self):
        share = Share.objects.create(
            member=self.member, paid_date=D(2026, 1, 1), cancelled_date=D(2026, 2, 1),
            termination_date=D(2026, 12, 31), payback_date=D(2027, 1, 15))
        response = self.get(f'/api/shares/{share.id}')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            'id': share.id, 'paid_date': '2026-01-01', 'cancelled_date': '2026-02-01',
            'termination_date': '2026-12-31', 'payback_date': '2027-01-15'})

    def test_not_cancelled(self):
        share = Share.objects.create(member=self.member, paid_date=D(2026, 1, 1))
        data = self.get(f'/api/shares/{share.id}').json()
        self.assertEqual(data['paid_date'], '2026-01-01')
        self.assertIsNone(data['cancelled_date'])
        self.assertIsNone(data['termination_date'])
        self.assertIsNone(data['payback_date'])


class SubscriptionApiTest(ApiTestBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.depot = Depot.objects.create(name='Aarau', weekday=2, location=Location.objects.create(name='Hof'))

    def test_active(self):
        sub = Subscription.objects.create(depot=self.depot, activation_date=D(2026, 3, 1), start_date=D(2026, 3, 1))
        self.assertEqual(self.get(f'/api/subscriptions/{sub.id}').json(), {
            'id': sub.id, 'activation_date': '2026-03-01', 'cancellation_date': None, 'deactivation_date': None})

    def test_cancelled_and_deactivated(self):
        sub = Subscription.objects.create(
            depot=self.depot, activation_date=D(2026, 3, 1), start_date=D(2026, 3, 1),
            cancellation_date=D(2026, 5, 1), deactivation_date=D(2026, 6, 30))
        data = self.get(f'/api/subscriptions/{sub.id}').json()
        self.assertEqual(data['cancellation_date'], '2026-05-01')
        self.assertEqual(data['deactivation_date'], '2026-06-30')


class BillApiTest(ApiTestBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.year = BusinessYear.objects.create(name='2026', start_date=D(2026, 1, 1), end_date=D(2026, 12, 31))

    def _bill(self, **kwargs):
        return Bill.objects.create(
            business_year=self.year, member=self.member, bill_date=D(2026, 9, 1), booking_date=D(2026, 9, 1), **kwargs)

    def test_paid(self):
        bill = self._bill(amount=120.5, paid=True)
        self.assertEqual(self.get(f'/api/bills/{bill.id}').json(), {'id': bill.id, 'paid': True, 'amount': 120.5})

    def test_open(self):
        bill = self._bill(amount=10)
        self.assertIs(self.get(f'/api/bills/{bill.id}').json()['paid'], False)
