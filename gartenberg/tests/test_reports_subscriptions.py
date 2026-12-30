"""Meldung inkonsistenter Abos (openspec: subscription-consistency-report)."""
import datetime

from django.urls import reverse
from juntagrico.entity.member import SubscriptionMembership
from juntagrico.entity.subs import Subscription, SubscriptionPart

from gartenberg.reports.subscriptions import inconsistent_subscriptions
from gartenberg.tests.reports_base import ReportTestBase
from gartenberg.tests.test_assignment_amount import form_data
from gartenberg.tests.test_jobs import at

JANUARY = datetime.date(2026, 1, 1)


class InconsistentSubscriptionsTest(ReportTestBase):
    JOB, PERMISSION = 'inconsistent-subscriptions', 'receive_inconsistent_subscriptions'

    def subscription(self, start=JANUARY, member=None, end=None):
        member = member or self.anna
        subscription = self.join(member, start, end)
        Subscription.objects.filter(pk=subscription.pk).update(primary_member=member)
        return subscription

    def set_join(self, subscription, date):
        """Direkt in der Datenbank; dass die Datenverwaltung das zulässt, zeigt `test_beitritt_nachtraeglich_verschoben`."""
        SubscriptionMembership.objects.filter(subscription=subscription).update(join_date=date)

    def assertInconsistent(self, *subscriptions):
        self.assertEqual([row['subscription'] for row in inconsistent_subscriptions()], list(subscriptions))

    def test_beitritt_nachtraeglich_verschoben(self):
        """Weist juntagrico das künftig ab, schlägt dieser Test fehl, und die Meldung kann entfallen."""
        subscription = self.subscription()
        self.assertInconsistent()
        self.client.force_login(self.superuser())
        url = reverse('admin:juntagrico_subscription_change', args=[subscription.pk])
        data = form_data(self.client.get(url))
        self.assertEqual(data['subscriptionmembership_set-0-join_date'], '2026-01-01')
        for value, expected in (('02.01.2026', datetime.date(2026, 1, 2)), ('', None)):
            with self.subTest(value=value):
                response = self.client.post(url, {**data, 'subscriptionmembership_set-0-join_date': value})
                self.assertEqual(response.status_code, 302)
                self.assertEqual(subscription.subscriptionmembership_set.get().join_date, expected)
                self.assertInconsistent(subscription)

    def test_gleicher_tag(self):
        self.subscription()
        self.assertInconsistent()
        self.assertSilent()

    def test_weitere_person_tritt_spaeter_bei(self):
        subscription = self.subscription()
        SubscriptionMembership.objects.create(
            member=self.member('Beat'), subscription=subscription, join_date=datetime.date(2026, 6, 1))
        self.assertInconsistent()

    def test_kuenftiger_bestandteil(self):
        subscription = self.subscription(self.days(30))
        self.set_join(subscription, None)
        self.assertInconsistent()
        self.assertEqual(SubscriptionPart.objects.count(), 1)

    def test_ab_heute(self):
        subscription = self.subscription(self.today)
        self.set_join(subscription, self.days(1))
        self.assertInconsistent(subscription)

    def test_beendetes_abo(self):
        subscription = self.subscription(end=datetime.date(2026, 6, 30))
        self.set_join(subscription, datetime.date(2026, 2, 1))
        self.assertInconsistent(subscription)

    def test_zwei_betroffene_bestandteile(self):
        subscription = self.subscription()
        for start in (JANUARY, datetime.date(2026, 7, 1)):
            SubscriptionPart.objects.create(subscription=subscription, type=self.half, activation_date=start)
        self.set_join(subscription, datetime.date(2026, 3, 1))
        with at(6, day=datetime.date(2026, 8, 10)):
            run, (message,) = self.run_report()
        self.assertIn('Inkonsistente Abos (1)', message.subject)
        self.assertIn('Bei diesem Abo ist', message.body)
        self.assertRegex(message.body, (
            r'- Anna Test, frühester Beitritt 01\.03\.2026\n'
            r'(  Gemüse Halb, aktiv ab 01\.01\.2026\n){2}'
            rf'  https?://\S+/admin/juntagrico/subscription/{subscription.pk}/change/\n'))
        self.assertNotIn('01.07.2026', message.body)

    def test_aelteste_aktivierung_zuerst_und_protokoll(self):
        self.assign(self.member('Dora'), self.PERMISSION)
        newer = self.subscription(datetime.date(2026, 5, 1))
        older = self.subscription(member=self.member('Beat'))
        Subscription.objects.filter(pk=newer.pk).update(primary_member=None)
        for subscription in (newer, older):
            self.set_join(subscription, None)
        self.assertInconsistent(older, newer)
        run, messages = self.run_report()
        self.assertIn('Bei diesen 2 Abos ist', messages[0].body)
        self.assertIn('- Beat Test, kein Beitritt\n', messages[0].body)
        self.assertIn('- Ohne Hauptbezüger:in, kein Beitritt\n', messages[0].body)
        self.assertEqual(run.result, 'Inkonsistente Abos: 2. Mail an 2 Empfänger.')
        self.assertEqual([line[9:] for line in run.log.splitlines()][:2],
                         [f'Inkonsistent: Abo {subscription.pk}' for subscription in (older, newer)])

    def test_korrigiert(self):
        subscription = self.subscription()
        self.set_join(subscription, None)
        self.body()
        self.body()
        self.set_join(subscription, JANUARY)
        self.assertSilent()
