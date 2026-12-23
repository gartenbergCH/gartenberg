import datetime
from unittest import mock

from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from juntagrico.entity.depot import Depot
from juntagrico.entity.location import Location
from juntagrico.entity.member import Member, Share, SubscriptionMembership
from juntagrico.entity.subs import Subscription, SubscriptionPart
from juntagrico.entity.subtypes import SubscriptionBundle, SubscriptionType
from juntagrico.entity.subtypes import SubscriptionCategory
from juntagrico_billing.models.bill import Bill, BillItem, BusinessYear
from juntagrico_billing.models.payment import Payment, PaymentType

from gartenberg.models import ApiAccessLog, ApiToken, DepotChange, ShareLoan, create_api_token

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
        for path in ('shares', 'subscriptions', 'bills', 'members'):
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


    @override_settings(STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    })
    def test_admin_shows_duration_and_keeps_entries_without_duration(self):
        old = ApiAccessLog.record('GET', '/api/old-entry', 200, None)
        new = ApiAccessLog.record('GET', '/api/new-entry', 200, None, 1234)
        self._login('root@e2e-test.local', is_staff=True, is_superuser=True)
        response = self.client.get('/admin/gartenberg/apiaccesslog/')
        self.assertContains(response, '/api/old-entry')
        self.assertContains(response, '/api/new-entry')
        self.assertContains(response, '1234')
        self.assertContains(response, 'Dauer (ms)')
        detail = self.client.get(f'/admin/gartenberg/apiaccesslog/{old.pk}/change/')
        self.assertEqual(detail.status_code, 200)
        self.assertContains(self.client.get(f'/admin/gartenberg/apiaccesslog/{new.pk}/change/'), '1234')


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

    def test_records_duration_for_all_outcomes(self):
        self.get('/api/shares/999999')
        self.get('/api/shares/1', token='falsch')
        self.get('/api/shares/abc')
        logs = ApiAccessLog.objects.all()
        self.assertEqual({log.status for log in logs}, {404, 401, 422})
        for log in logs:
            self.assertIsNotNone(log.duration_ms)
            self.assertGreaterEqual(log.duration_ms, 0)

    def test_duration_is_measured_in_milliseconds(self):
        with mock.patch('gartenberg.api.time.perf_counter', side_effect=[10.0, 10.25]):
            self.get('/api/shares/999999')
        self.assertEqual(ApiAccessLog.objects.get().duration_ms, 250)

    def test_record_duration_is_optional(self):
        self.assertIsNone(ApiAccessLog.record('GET', '/api/x', 200, None).duration_ms)
        self.assertEqual(ApiAccessLog.record('GET', '/api/x', 200, None, 7).duration_ms, 7)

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


def member_bank_json(member):
    return {**member_json(member), 'addr_street': member.addr_street, 'addr_zipcode': member.addr_zipcode,
            'addr_location': member.addr_location, 'iban': member.iban, 'login_active': True}


def member_detail_json(member):
    return {**member_json(member), 'addr_street': member.addr_street, 'addr_zipcode': member.addr_zipcode,
            'addr_location': member.addr_location, 'notes': member.notes}


def bill_json(bill, **extra):
    return {'id': bill.id, 'date': bill.bill_date.isoformat(), 'paid': bill.paid, 'amount': bill.amount,
            'member_id': bill.member_id, 'published': bill.published, 'notification_sent': bill.notification_sent,
            'subscription_ids': [], 'open_amount': bill.amount,
            'member': member_json(bill.member), **extra}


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
            'notes': 'Rückfrage offen', 'value': '750.00', 'borrowed': False,
            'member': member_bank_json(self.member)})

    def test_member_iban_unchanged(self):
        Member.objects.filter(pk=self.member.pk).update(iban='CH93 0076 2011 6238 5295 7')
        share = Share.objects.create(member=self.member, paid_date=D(2026, 1, 1))
        data = self.get(f'/api/shares/{share.id}').json()
        self.assertEqual(data['member']['iban'], 'CH93 0076 2011 6238 5295 7')

    def test_member_without_iban_is_empty_string(self):
        share = Share.objects.create(member=self.member, paid_date=D(2026, 1, 1))
        self.assertEqual(self.get(f'/api/shares/{share.id}').json()['member']['iban'], '')

    def test_iban_in_list(self):
        other = Member.objects.create(
            first_name='Rosa', last_name='B', email='rosa@e2e-test.local', addr_street='x 1',
            addr_zipcode='5000', addr_location='Aarau', phone='1', confirmed=True, iban='CH5604835012345678009')
        Member.objects.filter(pk=self.member.pk).update(iban='CH93 0076 2011 6238 5295 7')
        a = Share.objects.create(member=Member.objects.get(pk=self.member.pk), paid_date=D(2026, 1, 1))
        b = Share.objects.create(member=other, paid_date=D(2026, 1, 1))
        items = self.get(f'/api/shares?ids={a.id},{b.id}').json()['items']
        self.assertEqual({i['id']: i['member']['iban'] for i in items},
                         {a.id: 'CH93 0076 2011 6238 5295 7', b.id: 'CH5604835012345678009'})

    def test_member_address_unchanged(self):
        Member.objects.filter(pk=self.member.pk).update(
            addr_street='Musterweg 7', addr_zipcode='5000', addr_location='Aarau')
        share = Share.objects.create(member=self.member, paid_date=D(2026, 1, 1))
        member = self.get(f'/api/shares/{share.id}').json()['member']
        self.assertEqual((member['addr_street'], member['addr_zipcode'], member['addr_location']),
                         ('Musterweg 7', '5000', 'Aarau'))
        self.assertNotIn('notes', member)

    def test_empty_address_value_is_empty_string(self):
        Member.objects.filter(pk=self.member.pk).update(addr_street='')
        share = Share.objects.create(member=self.member, paid_date=D(2026, 1, 1))
        self.assertEqual(self.get(f'/api/shares/{share.id}').json()['member']['addr_street'], '')

    def test_address_in_list(self):
        other = Member.objects.create(
            first_name='Rosa', last_name='B', email='rosa@e2e-test.local', addr_street='Bahnhofstr. 2',
            addr_zipcode='3000', addr_location='Bern', phone='1', confirmed=True)
        Member.objects.filter(pk=self.member.pk).update(
            addr_street='Musterweg 7', addr_zipcode='5000', addr_location='Aarau')
        a = Share.objects.create(member=Member.objects.get(pk=self.member.pk), paid_date=D(2026, 1, 1))
        b = Share.objects.create(member=other, paid_date=D(2026, 1, 1))
        items = self.get(f'/api/shares?ids={a.id},{b.id}').json()['items']
        self.assertEqual({i['id']: (i['member']['addr_street'], i['member']['addr_zipcode'],
                                    i['member']['addr_location']) for i in items},
                         {a.id: ('Musterweg 7', '5000', 'Aarau'), b.id: ('Bahnhofstr. 2', '3000', 'Bern')})

    def test_no_address_without_token(self):
        Member.objects.filter(pk=self.member.pk).update(addr_street='Musterweg 7')
        share = Share.objects.create(member=self.member, paid_date=D(2026, 1, 1))
        response = self.get(f'/api/shares/{share.id}', token=None)
        self.assertEqual(response.status_code, 401)
        self.assertNotIn('Musterweg', response.content.decode())

    def test_no_iban_without_token(self):
        Member.objects.filter(pk=self.member.pk).update(iban='CH93 0076 2011 6238 5295 7')
        share = Share.objects.create(member=self.member, paid_date=D(2026, 1, 1))
        response = self.get(f'/api/shares/{share.id}', token=None)
        self.assertEqual(response.status_code, 401)
        self.assertNotIn('CH93', response.content.decode())

    def assert_login_active(self, expected):
        share = Share.objects.create(member=self.member, paid_date=D(2026, 1, 1))
        single = self.get(f'/api/shares/{share.id}').json()
        listed = self.get(f'/api/shares?ids={share.id}').json()['items'][0]
        self.assertIs(single['member']['login_active'], expected)
        self.assertIs(listed['member']['login_active'], expected)

    def test_login_active(self):
        self.assert_login_active(True)

    def test_login_inactive_when_user_is_deactivated(self):
        User.objects.filter(member=self.member).update(is_active=False)
        self.assert_login_active(False)

    def test_login_inactive_when_member_is_deactivated(self):
        # juntagrico sperrt das Login auch über das Mitglied; das Benutzerkonto bleibt dabei aktiv
        Member.objects.filter(pk=self.member.pk).update(deactivation_date=D.today())
        self.assertTrue(User.objects.get(member=self.member).is_active)
        self.assert_login_active(False)

    def test_login_active_until_future_deactivation(self):
        Member.objects.filter(pk=self.member.pk).update(deactivation_date=D.today() + datetime.timedelta(days=1))
        self.assert_login_active(True)

    def assert_borrowed(self, share, expected):
        single = self.get(f'/api/shares/{share.id}').json()
        listed = self.get(f'/api/shares?ids={share.id}').json()['items'][0]
        self.assertIs(single['borrowed'], expected)
        self.assertIs(listed['borrowed'], expected)

    def test_borrowed(self):
        share = Share.objects.create(member=self.member, paid_date=D(2026, 1, 1))
        self.assert_borrowed(share, False)  # nie erfasst
        loan = ShareLoan.objects.create(share=share, borrowed=True)
        self.assert_borrowed(share, True)
        loan.borrowed = False
        loan.save()
        self.assert_borrowed(share, False)

    def test_not_cancelled(self):
        share = Share.objects.create(member=self.member, paid_date=D(2026, 1, 1))
        data = self.get(f'/api/shares/{share.id}').json()
        self.assertEqual(data['paid_date'], '2026-01-01')
        self.assertIsNone(data['cancelled_date'])
        self.assertIsNone(data['termination_date'])
        self.assertIsNone(data['payback_date'])
        self.assertEqual(data['notes'], '')


class MemberApiTest(ApiTestBase):
    def get_member(self):
        response = self.get(f'/api/members/{self.member.id}')
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_only_base_data_and_login_status(self):
        # ohne Anteilschein und Abo; Adresse ist erfasst
        Member.objects.filter(pk=self.member.pk).update(iban='CH93 0076 2011 6238 5295 7', notes='intern')
        self.assertEqual(self.get_member(), {**member_json(self.member), 'login_active': True})

    def test_login_inactive_when_user_is_deactivated(self):
        User.objects.filter(member=self.member).update(is_active=False)
        self.assertIs(self.get_member()['login_active'], False)

    def test_login_status_follows_deactivation_date(self):
        for days, expected in ((-1, False), (0, False), (1, True)):
            with self.subTest(days=days):
                Member.objects.filter(pk=self.member.pk).update(
                    deactivation_date=D.today() + datetime.timedelta(days=days))
                self.assertTrue(User.objects.get(member=self.member).is_active)
                self.assertIs(self.get_member()['login_active'], expected)

    def test_previous_holder_of_moved_share(self):
        other = Member.objects.create(
            first_name='Berta', last_name='Beispiel', email='berta@e2e-test.local',
            addr_street='x 1', addr_zipcode='5000', addr_location='Aarau', phone='1', confirmed=True)
        share = Share.objects.create(member=self.member, paid_date=D(2026, 1, 1))
        share.member = other
        share.save()
        User.objects.filter(member=self.member).update(is_active=False)
        self.assertEqual(self.get_member(), {**member_json(self.member), 'login_active': False})
        self.assertEqual(self.get(f'/api/shares/{share.id}').json()['member'], member_bank_json(other))

    def test_unknown_id_is_404_with_detail(self):
        # Am JSON erkennen Abnehmer ein gelöschtes Mitglied (gegenüber einem fehlenden Endpunkt)
        response = self.get('/api/members/999999')
        self.assertEqual(response.status_code, 404)
        self.assertIn('detail', response.json())

    def test_no_data_without_token(self):
        for token in (None, 'falsch'):
            response = self.get(f'/api/members/{self.member.id}', token=token)
            self.assertEqual(response.status_code, 401)
            self.assertNotIn(self.member.last_name, response.content.decode())
            self.assertNotIn(self.member.email, response.content.decode())


class SubscriptionTestBase(ApiTestBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.depot = Depot.objects.create(name='Aarau', weekday=2, location=Location.objects.create(name='Hof'))
        cls.year = BusinessYear.objects.create(name='2026', start_date=D(2026, 1, 1), end_date=D(2026, 12, 31))
        cls.category = SubscriptionCategory.objects.create(name='Gemüse')
        bundle = SubscriptionBundle.objects.create(long_name='Paket', category=cls.category)
        cls.trial = SubscriptionType.objects.create(
            name='Probeabo', bundle=bundle, required_assignments=0, price=10)
        cls.regular = SubscriptionType.objects.create(
            name='Gemüse', bundle=bundle, required_assignments=4, price=100)

    def nachholen(self, sub, count=1):
        type_ = SubscriptionType.objects.create(
            name='1 Einsatz', bundle=SubscriptionBundle.objects.create(long_name='Einsatz nachholen'),
            required_assignments=1, price=0)
        for _ in range(count):
            SubscriptionPart.objects.create(subscription=sub, type=type_)
        return type_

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
        Subscription.objects.filter(pk=sub.pk).update(creation_date=None)
        self.assertEqual(self.get(f'/api/subscriptions/{sub.id}').json(), {
            'id': sub.id, 'activation_date': '2026-03-01', 'cancellation_date': None, 'deactivation_date': None,
            'end_date': None, 'creation_date': None, 'start_date': '2026-03-01',
            'depot': {'id': self.depot.id, 'name': 'Aarau'}, 'notes': '', 'primary_member': None, 'memberships': [],
            'parts': [], 'bills': []})

    def test_registration_fields(self):
        sub = self.sub(start_date=D(2027, 1, 1))
        Subscription.objects.filter(pk=sub.pk).update(creation_date=D(2026, 11, 2))
        data = self.get(f'/api/subscriptions/{sub.id}').json()
        self.assertEqual((data['creation_date'], data['start_date']), ('2026-11-02', '2027-01-01'))
        self.assertEqual(data['depot'], {'id': self.depot.id, 'name': 'Aarau'})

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
        self.assertEqual(data['primary_member'], member_detail_json(self.member))
        self.assertEqual(data['primary_member']['addr_location'], 'Aarau')
        self.assertEqual(data['notes'], 'Kündigung per Mail')

    def test_primary_member_has_address_and_notes_but_others_not(self):
        Member.objects.filter(pk=self.member.pk).update(notes='Wunsch: Mittwoch')
        member = Member.objects.get(pk=self.member.pk)
        sub = self.sub(activation_date=D(2026, 3, 1), primary_member=member)
        share = Share.objects.create(member=member)
        bill = self.bill(amount=1)
        self.assertEqual(self.get(f'/api/subscriptions/{sub.id}').json()['primary_member']['notes'], 'Wunsch: Mittwoch')
        self.assertEqual(self.get(f'/api/shares/{share.id}').json()['member'], member_bank_json(member))
        self.assertEqual(self.get(f'/api/bills/{bill.id}').json()['member'], member_json(member))

    def test_parts_sorted_by_activation(self):
        sub = self.sub(activation_date=D(2026, 3, 1))
        regular_part = SubscriptionPart.objects.create(
            subscription=sub, type=self.regular, activation_date=D(2026, 4, 1))
        trial_part = SubscriptionPart.objects.create(
            subscription=sub, type=self.trial, activation_date=D(2026, 3, 1), cancellation_date=D(2026, 3, 20),
            deactivation_date=D(2026, 3, 31))
        parts = self.get(f'/api/subscriptions/{sub.id}').json()['parts']
        self.assertEqual(parts, [
            {'id': trial_part.id, 'type': {'id': self.trial.id, 'name': 'Probeabo', 'category': 'Gemüse', 'bundle_name': 'Paket',
                          'required_assignments': 0.0, 'trial_days': 0}, 'activation_date': '2026-03-01',
             'cancellation_date': '2026-03-20', 'deactivation_date': '2026-03-31'},
            {'id': regular_part.id, 'type': {'id': self.regular.id, 'name': 'Gemüse', 'category': 'Gemüse',
                                             'bundle_name': 'Paket', 'required_assignments': 4.0, 'trial_days': 0}, 'activation_date': '2026-04-01',
             'cancellation_date': None, 'deactivation_date': None}])

    def test_parts_have_distinct_ids_even_for_same_type(self):
        sub = self.sub(activation_date=D(2026, 3, 1))
        first = SubscriptionPart.objects.create(subscription=sub, type=self.regular, activation_date=D(2026, 3, 1))
        second = SubscriptionPart.objects.create(subscription=sub, type=self.regular, activation_date=D(2026, 3, 1))
        single = [part['id'] for part in self.get(f'/api/subscriptions/{sub.id}').json()['parts']]
        listed = [part['id'] for part in self.get(f'/api/subscriptions?ids={sub.id}').json()['items'][0]['parts']]
        self.assertEqual(single, [first.id, second.id])
        self.assertEqual(listed, single)

    def test_part_type_without_category(self):
        type_ = SubscriptionType.objects.create(
            name='Ohne', bundle=SubscriptionBundle.objects.create(long_name='Lose'), required_assignments=0, price=1)
        sub = self.sub(activation_date=D(2026, 3, 1))
        SubscriptionPart.objects.create(subscription=sub, type=type_, activation_date=D(2026, 3, 1))
        part = self.get(f'/api/subscriptions/{sub.id}').json()['parts'][0]
        self.assertEqual(part['type']['category'], '')
        self.assertEqual(part['type']['bundle_name'], 'Lose')

    def test_part_type_bundle_name_differs_from_type_name(self):
        sub = self.sub(start_date=D(2027, 1, 1))
        self.nachholen(sub)
        type_ = self.get(f'/api/subscriptions/{sub.id}').json()['parts'][0]['type']
        self.assertEqual((type_['name'], type_['bundle_name']), ('1 Einsatz', 'Einsatz nachholen'))

    def test_part_type_empty_bundle_name(self):
        bundle = SubscriptionBundle.objects.create(long_name='')
        type_ = SubscriptionType.objects.create(name='Leer', bundle=bundle, required_assignments=0, price=1)
        sub = self.sub(activation_date=D(2026, 3, 1))
        SubscriptionPart.objects.create(subscription=sub, type=type_, activation_date=D(2026, 3, 1))
        self.assertEqual(self.get(f'/api/subscriptions/{sub.id}').json()['parts'][0]['type']['bundle_name'], '')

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
            bill_json(early), bill_json(late)])
        self.assertEqual(bills[0]['published'], False)

    def test_memberships_pending_and_joined(self):
        sub = self.sub(activation_date=D(2027, 1, 1))
        SubscriptionMembership.objects.create(member=self.member, subscription=sub)
        other = Member.objects.create(
            first_name='Eva', last_name='Muster', email='eva@e2e-test.local', addr_street='x 1',
            addr_zipcode='5000', addr_location='Aarau', phone='1', confirmed=True)
        SubscriptionMembership.objects.create(member=other, subscription=sub, join_date=D(2027, 1, 1))
        expected = [
            {'member': {'id': self.member.id, 'first_name': 'Franz', 'last_name': 'Muster'},
             'join_date': None, 'leave_date': None},
            {'member': {'id': other.id, 'first_name': 'Eva', 'last_name': 'Muster'},
             'join_date': '2027-01-01', 'leave_date': None}]
        self.assertEqual(self.get(f'/api/subscriptions/{sub.id}').json()['memberships'], expected)
        listed = self.get(f'/api/subscriptions?ids={sub.id}').json()['items'][0]
        self.assertEqual(listed['memberships'], expected)

    def test_memberships_not_invented(self):
        sub = self.sub(activation_date=D(2026, 3, 1), primary_member=self.member)
        SubscriptionMembership.objects.filter(subscription=sub).delete()
        self.assertEqual(self.get(f'/api/subscriptions/{sub.id}').json()['memberships'], [])

    def test_bills_carry_subscription_ids(self):
        sub = self.sub(activation_date=D(2026, 3, 1), primary_member=self.member)
        sub2 = self.sub(activation_date=D(2026, 3, 1), primary_member=self.member)
        mine = SubscriptionPart.objects.create(subscription=sub, type=self.regular)
        mine2 = SubscriptionPart.objects.create(subscription=sub, type=self.trial)
        theirs = SubscriptionPart.objects.create(subscription=sub2, type=self.regular)
        both = self.bill(amount=10)
        for part in (mine, mine2, theirs):
            BillItem.objects.create(bill=both, subscription_part=part, amount=1)
        only_second = self.bill(amount=5, bill_date=D(2026, 10, 1))
        BillItem.objects.create(bill=only_second, subscription_part=theirs, amount=1)
        free = self.bill(amount=1, bill_date=D(2026, 11, 1))
        BillItem.objects.create(bill=free, description='frei', amount=1)
        bills = self.get(f'/api/subscriptions/{sub.id}').json()['bills']
        self.assertEqual([bill['subscription_ids'] for bill in bills],
                         [sorted([sub.id, sub2.id]), [sub2.id], []])
        self.assertEqual(self.get(f'/api/bills/{only_second.id}').json()['subscription_ids'], [sub2.id])
        self.assertEqual(self.get(f'/api/bills?ids={both.id}').json()['items'][0]['subscription_ids'],
                         sorted([sub.id, sub2.id]))

    def test_no_primary_member_has_no_bills(self):
        self.bill(amount=10)
        sub = self.sub(activation_date=D(2026, 3, 1))
        self.assertEqual(self.get(f'/api/subscriptions/{sub.id}').json()['bills'], [])


class BillApiTest(SubscriptionTestBase):
    def test_paid(self):
        bill = self.bill(amount=120.5, paid=True, bill_date=D(2026, 11, 2))
        self.assertEqual(self.get(f'/api/bills/{bill.id}').json(), bill_json(bill))

    def test_open(self):
        bill = self.bill(amount=10)
        self.assertIs(self.get(f'/api/bills/{bill.id}').json()['paid'], False)

    def test_published_and_open_amount(self):
        bill = self.bill(amount=120.5, published=True)
        data = self.get(f'/api/bills/{bill.id}').json()
        self.assertEqual((data['published'], data['amount'], data['open_amount']), (True, 120.5, 120.5))
        payment_type = PaymentType.objects.create(name='Bank', booking_account='1000')
        for amount in (50.0, 20.25):
            Payment.objects.create(bill=bill, type=payment_type, paid_date=D(2026, 9, 5), amount=amount)
        data = self.get(f'/api/bills/{bill.id}').json()
        self.assertEqual((data['amount'], data['open_amount']), (120.5, 50.25))

    def test_notification_sent_independent_of_published(self):
        bill = self.bill(amount=10, published=True)
        data = self.get(f'/api/bills/{bill.id}').json()
        self.assertEqual((data['published'], data['notification_sent']), (True, False))
        Bill.objects.filter(pk=bill.pk).update(notification_sent=True, published=False)
        data = self.get(f'/api/bills/{bill.id}').json()
        self.assertEqual((data['published'], data['notification_sent']), (False, True))

    def test_not_published(self):
        bill = self.bill(amount=10)
        self.assertIs(self.get(f'/api/bills/{bill.id}').json()['published'], False)


class DepotChangeApiTest(SubscriptionTestBase):
    URL = '/api/depot-changes'

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.baden = Depot.objects.create(name='Baden', weekday=2, location=cls.depot.location)

    def change(self, sub=None, **kwargs):
        """Zeitpunkte als Ortszeit-Text, z.B. `requested_at='2026-12-01 10:00'`."""
        kwargs = {key: timezone.make_aware(datetime.datetime.fromisoformat(value)) for key, value in kwargs.items()}
        return DepotChange.objects.create(
            subscription=sub or self.sub(), old_depot=self.depot, old_depot_name='Aarau',
            new_depot=self.baden, new_depot_name='Baden', **kwargs)

    def ids(self, query):
        response = self.get(f'{self.URL}?{query}')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['count'], len(response.json()['items']))
        return [item['id'] for item in response.json()['items']]

    def three(self):
        return (self.change(requested_at='2026-12-01 10:00'),
                self.change(requested_at='2026-12-01 10:00', applied_at='2026-12-20 10:00'),
                self.change(requested_at='2026-12-01 10:00', withdrawn_at='2026-12-10 10:00'))

    def test_single_in_each_status(self):
        for change, status in zip(self.three(), ('pending', 'applied', 'withdrawn'), strict=True):
            data = self.get(f'{self.URL}/{change.id}').json()
            self.assertEqual(data, {
                'id': change.id, 'subscription_id': change.subscription_id, 'status': status,
                'old_depot': {'id': self.depot.id, 'name': 'Aarau'}, 'new_depot': {'id': self.baden.id, 'name': 'Baden'},
                'requested_at': '2026-12-01T09:00:00Z',
                'applied_at': '2026-12-20T09:00:00Z' if status == 'applied' else None,
                'withdrawn_at': '2026-12-10T09:00:00Z' if status == 'withdrawn' else None})
            self.assertEqual(self.get(f'{self.URL}?ids={change.id}').json()['items'], [data])

    def test_unknown_id_and_token(self):
        self.assertEqual(self.get(f'{self.URL}/999999').status_code, 404)
        change = self.change()
        for url in (f'{self.URL}/{change.id}', f'{self.URL}?status=pending'):
            self.assertEqual(self.get(url, token=None).status_code, 401)
            self.assertEqual(self.get(url, token='falsch').status_code, 401)

    def test_deleted_and_renamed_depot(self):
        change = self.change(applied_at='2026-12-20 10:00')
        Subscription.objects.update(depot=self.baden)
        self.depot.delete()
        Depot.objects.filter(pk=self.baden.pk).update(name='Baden Bahnhof')
        data = self.get(f'{self.URL}/{change.id}').json()
        self.assertEqual(data['old_depot'], {'id': None, 'name': 'Aarau'})
        self.assertEqual(data['new_depot'], {'id': self.baden.id, 'name': 'Baden Bahnhof'})

    def test_status(self):
        pending, applied, withdrawn = self.three()
        self.assertEqual(self.ids('status=pending'), [pending.id])
        self.assertEqual(self.ids('status=applied'), [applied.id])
        self.assertEqual(self.ids('status=withdrawn'), [withdrawn.id])

    def test_changed_since_uses_every_timestamp(self):
        pending, applied, withdrawn = self.three()
        self.change()  # übernommen, ohne Zeitpunkt
        self.assertEqual(self.ids('changed_since=2026-12-01'), [pending.id, applied.id, withdrawn.id])
        self.assertEqual(self.ids('changed_since=2026-12-05'), [applied.id, withdrawn.id])
        self.assertEqual(self.ids('changed_since=2026-12-15'), [applied.id])
        self.assertEqual(self.ids('changed_since=2026-12-21'), [])

    def test_changed_since_uses_local_day(self):
        self.change(requested_at='2026-12-14 23:59')
        # 00:30 Ortszeit ist in UTC noch der Vortag
        after_midnight = self.change(requested_at='2026-12-15 00:30')
        self.assertEqual(self.ids('changed_since=2026-12-15'), [after_midnight.id])

    def test_subscription_id_and_combination(self):
        sub = self.sub()
        applied, pending = self.change(sub, applied_at='2026-12-20 10:00'), self.change(sub)
        other = self.change()
        self.assertEqual(self.ids(f'subscription_id={sub.id}'), [applied.id, pending.id])
        self.assertEqual(self.ids(f'subscription_id={sub.id}&status=pending'), [pending.id])
        self.assertEqual(self.ids(f'ids={other.id},{applied.id},999999'), [applied.id, other.id])

    def test_invalid_requests_are_422(self):
        too_many = ','.join(str(i) for i in range(101))
        for query in ('', 'status=offen', 'changed_since=gestern', 'subscription_id=x', f'ids={too_many}',
                      'status=pending&limit=501'):
            self.assertEqual(self.get(f'{self.URL}?{query}').status_code, 422, query)

    def test_pagination(self):
        sub = self.sub()
        changes = [self.change(sub) for _ in range(3)]
        data = self.get(f'{self.URL}?status=pending&limit=2&offset=1').json()
        self.assertEqual(([item['id'] for item in data['items']], data['count']), ([c.id for c in changes[1:]], 3))

    def test_openapi(self):
        spec = self.get('/api/openapi.json', token=None).json()
        operation = spec['paths'][self.URL]['get']
        self.assertIn('Einführung', operation['description'])
        params = {p['name']: p for p in operation['parameters']}
        for name in ('status', 'changed_since', 'subscription_id', 'ids'):
            self.assertTrue(params[name]['description'], name)
        self.assertIn(f'{self.URL}/{{id}}', spec['paths'])
        for name, field in spec['components']['schemas']['DepotChangeOut']['properties'].items():
            self.assertTrue(field.get('description'), name)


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

    def test_subscriptions_not_deactivated_before(self):
        open_ = self.sub(activation_date=D(2026, 1, 1))
        later = self.sub(activation_date=D(2026, 1, 1), cancellation_date=D(2026, 5, 1),
                         deactivation_date=D(2026, 12, 31), end_date=D(2026, 12, 31))
        self.sub(activation_date=D(2026, 1, 1), cancellation_date=D(2026, 5, 1),
                 deactivation_date=D(2026, 6, 30), end_date=D(2026, 6, 30))
        self.assertEqual(self.ids('/api/subscriptions?not_deactivated_before=2026-12-01'), [open_.id, later.id])

    def test_subscriptions_part_type_name_contains(self):
        trial = self.sub(activation_date=D(2026, 1, 1))
        SubscriptionPart.objects.create(subscription=trial, type=self.trial, activation_date=D(2026, 1, 1))
        SubscriptionPart.objects.create(subscription=trial, type=self.trial, activation_date=D(2026, 2, 1))
        regular = self.sub(activation_date=D(2026, 1, 1))
        SubscriptionPart.objects.create(subscription=regular, type=self.regular, activation_date=D(2026, 1, 1))
        response = self.get('/api/subscriptions?part_type_name_contains=PROBE')
        self.assertEqual([item['id'] for item in response.json()['items']], [trial.id])
        self.assertEqual(response.json()['count'], 1)

    def test_empty_part_type_name_is_422(self):
        self.assertEqual(self.get('/api/subscriptions?part_type_name_contains=').status_code, 422)

    def test_subscriptions_part_bundle_name_contains(self):
        wanted = self.sub(primary_member=self.member, start_date=D(2027, 1, 1))
        self.nachholen(wanted, count=2)
        other = self.sub(primary_member=self.other_member(), activation_date=D(2026, 1, 1))
        SubscriptionPart.objects.create(subscription=other, type=self.regular, activation_date=D(2026, 1, 1))
        base = f'/api/subscriptions?member_id={self.member.id}'
        for text in ('Einsatz nachholen', 'NACHHOL'):
            response = self.get(f'{base}&part_bundle_name_contains={text}')
            self.assertEqual([item['id'] for item in response.json()['items']], [wanted.id])
            self.assertEqual(response.json()['count'], 1)
        self.assertEqual(self.ids('/api/subscriptions?part_bundle_name_contains=nachhol'), [wanted.id])

    def test_part_type_name_filter_ignores_bundle_name(self):
        self.nachholen(self.sub(start_date=D(2027, 1, 1)))
        self.assertEqual(self.ids('/api/subscriptions?part_type_name_contains=nachhol'), [])

    def test_empty_part_bundle_name_is_422(self):
        self.assertEqual(self.get('/api/subscriptions?part_bundle_name_contains=').status_code, 422)

    def change_sub(self, leaving=True, new=True, **kwargs):
        sub = self.sub(activation_date=D(2026, 1, 1), **kwargs)
        SubscriptionPart.objects.create(subscription=sub, type=self.regular, activation_date=D(2026, 1, 1),
                                        cancellation_date=D(2026, 11, 1) if leaving else None,
                                        deactivation_date=None)
        if new:
            SubscriptionPart.objects.create(subscription=sub, type=self.regular)
        return sub

    def test_open_part_change(self):
        wanted = self.change_sub()
        self.change_sub(new=False)
        self.change_sub(leaving=False)
        response = self.get('/api/subscriptions?open_part_change=true')
        self.assertEqual([item['id'] for item in response.json()['items']], [wanted.id])
        self.assertEqual(len(response.json()['items'][0]['parts']), 2)

    def test_open_part_change_keeps_deactivated_parts_in_response(self):
        sub = self.change_sub()
        SubscriptionPart.objects.create(subscription=sub, type=self.trial, activation_date=D(2026, 1, 1),
                                        cancellation_date=D(2026, 2, 1), deactivation_date=D(2026, 2, 28))
        items = self.get('/api/subscriptions?open_part_change=true').json()['items']
        self.assertEqual([item['id'] for item in items], [sub.id])
        self.assertEqual(len(items[0]['parts']), 3)

    def test_open_part_change_ignores_deactivated_leaving_part(self):
        sub = self.sub(activation_date=D(2026, 1, 1))
        SubscriptionPart.objects.create(subscription=sub, type=self.regular, activation_date=D(2026, 1, 1),
                                        cancellation_date=D(2026, 2, 1), deactivation_date=D(2026, 2, 28))
        SubscriptionPart.objects.create(subscription=sub, type=self.regular)
        self.assertEqual(self.ids('/api/subscriptions?open_part_change=true'), [])

    def test_open_part_change_activated_part_is_not_new(self):
        sub = self.change_sub(new=False)
        SubscriptionPart.objects.create(subscription=sub, type=self.regular, activation_date=D(2027, 1, 1))
        self.assertEqual(self.ids('/api/subscriptions?open_part_change=true'), [])

    def test_open_part_change_excludes_cancelled_subscription(self):
        self.change_sub(cancellation_date=D(2026, 11, 1))
        self.assertEqual(self.ids('/api/subscriptions?open_part_change=true'), [])

    def test_open_part_change_combines_with_ids_and_not_deactivated_before(self):
        keep, early = self.change_sub(), self.change_sub()
        Subscription.objects.filter(pk=early.pk).update(deactivation_date=D(2026, 6, 30))
        url = f'/api/subscriptions?open_part_change=true&ids={keep.id},{early.id}&not_deactivated_before=2026-12-01'
        response = self.get(url)
        self.assertEqual([item['id'] for item in response.json()['items']], [keep.id])
        self.assertEqual(response.json()['count'], 1)

    def test_open_part_change_lists_subscription_once(self):
        sub = self.change_sub()
        SubscriptionPart.objects.create(subscription=sub, type=self.regular, activation_date=D(2026, 1, 1),
                                        cancellation_date=D(2026, 12, 1))
        SubscriptionPart.objects.create(subscription=sub, type=self.regular)
        response = self.get('/api/subscriptions?open_part_change=true')
        self.assertEqual(([item['id'] for item in response.json()['items']], response.json()['count']), ([sub.id], 1))

    def test_not_activated(self):
        wanted = self.sub()
        old = self.sub()
        Subscription.objects.filter(pk=old.pk).update(creation_date=D(2020, 1, 1))
        self.sub(activation_date=D(2026, 3, 1))
        self.sub(cancellation_date=D(2026, 4, 1))
        self.sub(activation_date=D(2026, 3, 1), cancellation_date=D(2026, 4, 1), deactivation_date=D(2026, 5, 1))
        response = self.get('/api/subscriptions?not_activated=true')
        self.assertEqual([item['id'] for item in response.json()['items']], [wanted.id, old.id])
        response = self.get(f'/api/subscriptions?not_activated=true&ids={old.id}')
        self.assertEqual([item['id'] for item in response.json()['items']], [old.id])

    def test_not_activated_false_is_422(self):
        self.assertEqual(self.get('/api/subscriptions?not_activated=false').status_code, 422)

    def test_open_part_change_false_is_422(self):
        self.assertEqual(self.get('/api/subscriptions?open_part_change=false').status_code, 422)

    def other_member(self):
        return Member.objects.create(first_name='Hans', last_name='Test', email='hans@e2e-test.local', addr_street='x 1',
                                     addr_zipcode='5000', addr_location='Aarau', phone='1', confirmed=True)

    def test_subscriptions_member_id(self):
        other = self.other_member()
        as_primary = self.sub(primary_member=self.member, activation_date=D(2026, 1, 1))
        as_co = self.sub(primary_member=other, activation_date=D(2026, 1, 1))
        # Mitgliedschaft ohne join_date (Beitritt ausstehend) zählt ebenfalls; bulk_create umgeht die Konsistenzprüfung
        SubscriptionMembership.objects.bulk_create([SubscriptionMembership(member=self.member, subscription=as_co)])
        self.sub(primary_member=other, activation_date=D(2026, 1, 1))
        response = self.get(f'/api/subscriptions?member_id={self.member.id}')
        self.assertEqual([item['id'] for item in response.json()['items']], [as_primary.id, as_co.id])
        self.assertEqual(response.json()['count'], 2)

    def test_subscriptions_member_id_with_part_type_name(self):
        other = self.other_member()
        wanted = self.sub(primary_member=self.member, start_date=D(2027, 1, 1))
        SubscriptionPart.objects.create(subscription=wanted, type=self.regular)
        without_part = self.sub(primary_member=other, activation_date=D(2026, 1, 1))
        SubscriptionMembership.objects.bulk_create([SubscriptionMembership(member=self.member, subscription=without_part)])
        elsewhere = self.sub(primary_member=other, start_date=D(2027, 1, 1))
        SubscriptionPart.objects.create(subscription=elsewhere, type=self.regular)
        self.assertEqual(
            self.ids(f'/api/subscriptions?member_id={self.member.id}&part_type_name_contains=gemüse'), [wanted.id])

    def test_invalid_member_id_is_422(self):
        self.assertEqual(self.get('/api/subscriptions?member_id=abc').status_code, 422)

    def paid_back_share(self, payback_date):
        return Share.objects.create(
            member=self.member, paid_date=D(2025, 1, 1), cancelled_date=D(2025, 2, 1),
            termination_date=D(2025, 12, 31), payback_date=payback_date)

    def test_shares_not_paid_back_before(self):
        open_ = Share.objects.create(member=self.member)
        later = self.paid_back_share(D(2026, 12, 31))
        self.paid_back_share(D(2026, 6, 30))
        self.assertEqual(self.ids('/api/shares?not_paid_back_before=2026-12-01'), [open_.id, later.id])

    def test_shares_member_id(self):
        other = self.other_member()
        mine = Share.objects.create(member=self.member)
        paid_back = self.paid_back_share(D(2026, 6, 30))
        Share.objects.create(member=other)
        response = self.get(f'/api/shares?member_id={self.member.id}').json()
        self.assertEqual(([item['id'] for item in response['items']], response['count']),
                         ([mine.id, paid_back.id], 2))
        empty = self.get(f'/api/shares?member_id={other.id + 1000}').json()
        self.assertEqual((empty['items'], empty['count']), ([], 0))

    def test_shares_member_id_combines_with_cancelled_since(self):
        Share.objects.create(member=self.member)
        cancelled = Share.objects.create(member=self.member, cancelled_date=D(2026, 11, 10))
        self.assertEqual(self.ids(f'/api/shares?member_id={self.member.id}&cancelled_since=2026-11-01'), [cancelled.id])

    def test_invalid_share_member_id_is_422(self):
        self.assertEqual(self.get('/api/shares?member_id=abc').status_code, 422)

    def test_bills_until_includes_day_and_combines_with_since(self):
        for day in (D(2026, 10, 1), D(2026, 11, 1), D(2026, 11, 20)):
            self.bill(amount=1, bill_date=day)
        self.assertEqual(len(self.ids('/api/bills?until=2026-11-01')), 2)
        self.assertEqual(len(self.ids('/api/bills?since=2026-11-01&until=2026-11-01')), 1)

    def test_bills_published_and_dunning_candidates(self):
        today = timezone.localdate()
        old, recent = today - datetime.timedelta(days=40), today - datetime.timedelta(days=10)
        wanted = self.bill(amount=1, published=True, bill_date=old)
        self.bill(amount=1, published=True, bill_date=recent)
        self.bill(amount=1, bill_date=old)
        self.bill(amount=1, published=True, paid=True, bill_date=old)
        self.assertEqual(len(self.ids('/api/bills?published=true')), 3)
        until = today - datetime.timedelta(days=30)
        self.assertEqual(self.ids(f'/api/bills?paid=false&published=true&until={until}'), [wanted.id])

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

    def test_iban_only_on_shares(self):
        Member.objects.filter(pk=self.member.pk).update(iban='CH93 0076 2011 6238 5295 7')
        member = Member.objects.get(pk=self.member.pk)
        Share.objects.create(member=member)
        bill = self.bill(member=member, amount=1)
        sub = self.sub(activation_date=D(2026, 3, 1), primary_member=member)
        for url in (f'/api/bills/{bill.id}', f'/api/subscriptions/{sub.id}', f'/api/members/{member.id}/work-history'):
            body = self.get(url).content.decode()
            self.assertNotIn('iban', body, url)
            self.assertNotIn('CH93', body, url)

    def test_login_active_only_on_shares_and_member(self):
        member = Member.objects.get(pk=self.member.pk)
        bill = self.bill(member=member, amount=1)
        sub = self.sub(activation_date=D(2026, 3, 1), primary_member=member)
        for url in (f'/api/bills/{bill.id}', f'/api/subscriptions/{sub.id}', f'/api/members/{member.id}/work-history'):
            response = self.get(url)
            self.assertEqual(response.status_code, 200, url)
            self.assertNotIn('login_active', response.content.decode(), url)

    def test_address_not_on_bill_and_work_history(self):
        member = Member.objects.get(pk=self.member.pk)
        bill = self.bill(member=member, amount=1)
        for url in (f'/api/bills/{bill.id}', f'/api/members/{member.id}/work-history'):
            self.assertNotIn('addr_', self.get(url).content.decode(), url)

    def test_query_count_independent_of_list_length(self):
        def build(n):
            for _ in range(n):
                member = Member.objects.create(
                    first_name='M', last_name='N', email=f'm{Member.objects.count()}@e2e-test.local',
                    addr_street='x 1', addr_zipcode='5000', addr_location='Aarau', phone='1', confirmed=True)
                share = Share.objects.create(member=member)
                Share.objects.create(member=member)  # ohne ShareLoan
                ShareLoan.objects.create(share=share, borrowed=True)
                bill = self.bill(member=member, amount=1)
                BillItem.objects.create(bill=bill, description='x', amount=1)
                Payment.objects.create(bill=bill, type=self.payment_type, paid_date=D(2026, 9, 5), amount=0.5)
                sub = self.sub(activation_date=D(2026, 1, 1), primary_member=member)
                part = SubscriptionPart.objects.create(subscription=sub, type=self.regular, activation_date=D(2026, 1, 1))
                BillItem.objects.create(bill=bill, subscription_part=part, amount=1)
                depots = [Depot.objects.create(name=f'{side}{sub.id}', weekday=2, location=self.depot.location)
                          for side in ('alt', 'neu')]
                DepotChange.objects.create(subscription=sub, old_depot=depots[0], new_depot=depots[1])
        self.payment_type = PaymentType.objects.create(name='Bank', booking_account='1000')
        urls = ('/api/subscriptions?created_since=2020-01-01', '/api/bills?paid=false', '/api/shares?not_paid_back_before=2000-01-01',
                '/api/depot-changes?status=pending')
        build(1)
        with CaptureQueriesContext(connection) as one:
            for url in urls:
                self.get(url)
        build(5)
        with CaptureQueriesContext(connection) as many:
            for url in urls:
                self.get(url)
        self.assertEqual(len(one), len(many))

    def test_openapi_describes_lists_and_new_fields(self):
        spec = self.get('/api/openapi.json', token=None).json()
        for path in ('/api/subscriptions', '/api/shares', '/api/bills'):
            self.assertIn(path, spec['paths'])
        schemas = spec['components']['schemas']
        self.assertTrue({'primary_member', 'parts', 'bills'} <= set(schemas['SubscriptionOut']['properties']))
        self.assertIn('member', schemas['ShareOut']['properties'])
        borrowed = schemas['ShareOut']['properties']['borrowed']
        self.assertEqual(borrowed['type'], 'boolean')
        self.assertNotIn('anyOf', borrowed)
        self.assertNotIn('nullable', borrowed)
        self.assertTrue(borrowed['description'])
        self.assertIn('borrowed', schemas['ShareOut']['required'])

        self.assertTrue({'creation_date', 'start_date', 'depot'} <= set(schemas['SubscriptionOut']['properties']))
        self.assertTrue({'published', 'open_amount', 'member'} <= set(schemas['BillOut']['properties']))
        for field in ('published', 'notification_sent', 'subscription_ids'):
            self.assertTrue(schemas['BillOut']['properties'][field]['description'])
        self.assertTrue(schemas['SubscriptionOut']['properties']['memberships']['description'])
        self.assertIn('Probe-Typen', schemas['PartTypeOut']['properties']['trial_days']['description'])
        self.assertIn('subscription_ids', schemas['SubscriptionOut']['properties']['bills']['description'])
        self.assertIn('category', schemas['PartTypeOut']['properties'])
        self.assertTrue(schemas['PartTypeOut']['properties']['bundle_name']['description'])
        self.assertTrue(schemas['PartOut']['properties']['id']['description'])
        self.assertIn('addr_street', schemas['MemberDetailOut']['properties'])
        self.assertNotIn('addr_street', schemas['MemberOut']['properties'])
        self.assertTrue(schemas['MemberBankOut']['properties']['iban']['description'])
        for field in ('addr_street', 'addr_zipcode', 'addr_location'):
            self.assertTrue(schemas['MemberBankOut']['properties'][field]['description'])
        self.assertNotIn('notes', schemas['MemberBankOut']['properties'])
        self.assertNotIn('iban', schemas['MemberOut']['properties'])
        self.assertNotIn('iban', schemas['MemberDetailOut']['properties'])
        for name in ('MemberBankOut', 'MemberLoginOut'):
            login_active = schemas[name]['properties']['login_active']
            self.assertEqual(login_active['type'], 'boolean')
            self.assertNotIn('anyOf', login_active)
            self.assertNotIn('nullable', login_active)
            self.assertTrue(login_active['description'])
            self.assertIn('login_active', schemas[name]['required'])
        self.assertNotIn('login_active', schemas['MemberOut']['properties'])
        self.assertNotIn('login_active', schemas['MemberDetailOut']['properties'])
        self.assertEqual(schemas['ShareOut']['properties']['member']['$ref'], '#/components/schemas/MemberBankOut')
        params = {p['name'] for path, names in (
            ('/api/subscriptions', None), ('/api/shares', None), ('/api/bills', None))
            for p in spec['paths'][path]['get']['parameters']}
        self.assertTrue({'not_deactivated_before', 'part_type_name_contains', 'part_bundle_name_contains', 'open_part_change', 'not_activated',
                         'not_paid_back_before',
                         'until',
                         'published'} <= params)
        share_params = {p['name']: p for p in spec['paths']['/api/shares']['get']['parameters']}
        self.assertTrue(share_params['member_id']['description'])
