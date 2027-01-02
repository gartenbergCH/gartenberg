"""Meldung der offenen Punkte bei den Rechnungen (openspec: unpaid-items-reports)."""
import datetime
import re
from urllib.parse import urlsplit

from django.urls import reverse
from juntagrico.entity.subs import Subscription, SubscriptionPart, SubscriptionSurcharge
from juntagrico.entity.subtypes import SubscriptionType
from juntagrico_billing.models.bill import Bill, BusinessYear
from juntagrico_billing.models.payment import Payment, PaymentType
from juntagrico_billing.util.billing import create_bill, get_billable_items, group_billables_by_member

from gartenberg.reports.bills import pending_bills
from gartenberg.tests.reports_base import ReportTestBase

PENDING, UNPUBLISHED, UNANNOUNCED, UNPAID = SECTIONS = (
    'Anstehende Rechnungen', 'Unveröffentlichte Rechnungen', 'Noch nicht per Mail angekündigte Rechnungen',
    'Unbezahlte Rechnungen')


class BillsTestBase(ReportTestBase):
    """Rechnungen gelten ohne andere Angabe als veröffentlicht und angekündigt."""
    JOB, PERMISSION = 'unpaid-bills', 'receive_unpaid_bills'

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.year = BusinessYear.objects.create(
            name='Jahr A', start_date=cls.today.replace(month=1, day=1), end_date=cls.today.replace(month=12, day=31))
        cls.payment_type = PaymentType.objects.create(name='Bank', booking_account='1020')

    def bill(self, age=60, amount=100, paid_amounts=(), **fields):
        date = self.days(-age)
        bill = Bill.objects.create(**{
            'business_year': self.year, 'member': self.anna, 'bill_date': date, 'booking_date': date, 'published': True,
            'notification_sent': True, **fields})
        # Sonst gälte die Summe der Positionen, hier 0, und schon eine Teilzahlung machte die Rechnung bezahlt
        Bill.objects.filter(pk=bill.pk).update(amount=amount)
        bill.refresh_from_db()
        for paid in paid_amounts:
            Payment.objects.create(bill=bill, type=self.payment_type, paid_date=self.today, amount=paid)
        return bill

    def assertSections(self, body, *expected):
        """Genau diese Abschnitte, in der Reihenfolge des Ablaufs."""
        self.assertEqual([line for line in body.splitlines() if line in SECTIONS], list(expected))


class BillsMailTest(BillsTestBase):
    """Gemeinsame Mail zu den Rechnungen, unveröffentlichte und nicht angekündigte"""
    def test_mehrere_punkte_in_einer_mail(self):
        self.assign(self.anna, self.PERMISSION)
        self.bill()
        self.bill(0, published=False, notification_sent=False)
        run, messages = self.run_report()
        self.assertCountEqual([message.to for message in messages], [[self.rita.email], [self.anna.email]])
        for message in messages:
            self.assertIn('Rechnungen: 1 unveröffentlicht, 1 unbezahlt', message.subject)
            self.assertSections(message.body, UNPUBLISHED, UNPAID)
        self.assertEqual(run.result, 'Rechnungen: 1 unveröffentlicht, 1 unbezahlt. Mail an 2 Empfänger.')

    def test_nichts_offen(self):
        self.bill(paid=True)
        self.assertSilent()

    def test_unveroeffentlicht_unabhaengig_von_alter_und_jahr(self):
        old_year = BusinessYear.objects.create(
            name='2020', start_date=datetime.date(2020, 1, 1), end_date=datetime.date(2020, 12, 31))
        bills = [self.bill(0, published=False), self.bill(900, published=False, business_year=old_year)]
        run, (message,) = self.run_report()
        self.assertSections(message.body, UNPUBLISHED)
        self.assertIn('\n2 Rechnungen sind erstellt,', message.body)
        self.assertIn(f'Unveröffentlicht: Rechnung {bills[0].pk}, {bills[1].pk}\n', run.log)

    def test_veroeffentlicht_aber_nicht_angekuendigt(self):
        bill = self.bill(0, notification_sent=False)
        run, (message,) = self.run_report()
        self.assertIn('Rechnungen: 1 nicht angekündigt', message.subject)
        self.assertSections(message.body, UNANNOUNCED)
        self.assertIn('\n1 Rechnung ist veröffentlicht,', message.body)
        self.assertIn(f'Nicht angekündigt: Rechnung {bill.pk}\n', run.log)

    def test_weder_veroeffentlicht_noch_angekuendigt(self):
        self.bill(published=False, notification_sent=False)
        self.assertSections(self.body(), UNPUBLISHED)

    def test_nicht_angekuendigt_und_unbezahlt(self):
        self.bill(notification_sent=False)
        self.assertSections(self.body(), UNANNOUNCED, UNPAID)

    def test_links(self):
        self.join(self.anna, self.year.start_date)
        Subscription.objects.update(primary_member=self.anna)
        self.bill(published=False)
        bill = self.bill(notification_sent=False)
        body = self.body()
        self.assertSections(body, *SECTIONS)
        links = [urlsplit(link).path for link in re.findall(r'https?://\S+/(?:jb|admin)/\S+', body)]
        self.assertEqual(links, [
            reverse('jb:pending-bills-list'), reverse('jb:unpublished-bills-list'), reverse('jb:bills-notify'),
            reverse('admin:juntagrico_billing_bill_change', args=[bill.pk])])
        # Die Seiten von juntagrico-billing brauchen nur das Recht für die Buchhaltung
        self.client.force_login(self.user('Berta', 'is_book_keeper'))
        for link in links[:3]:
            with self.subTest(link=link):
                self.assertEqual(self.client.get(link).status_code, 200)


class PendingBillsTest(BillsTestBase):
    """Meldung anstehender Rechnungen"""
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        BusinessYear.objects.all().delete()
        # Nicht in der Reihenfolge angelegt, in der sie gemeldet werden
        cls.y2026, cls.y2024, cls.y2025 = (BusinessYear.objects.create(
            name=str(year), start_date=datetime.date(year, 1, 1), end_date=datetime.date(year, 12, 31))
            for year in (2026, 2024, 2025))
        cls.beat = cls.member('Beat')

    def subscribe(self, member, year):
        """Abo mit einem Bestandteil, nur in diesem Jahr."""
        subscription = self.join(member, year.start_date, year.end_date)
        Subscription.objects.filter(pk=subscription.pk).update(primary_member=member)
        subscription.refresh_from_db()
        return subscription

    def add_part(self, subscription, **fields):
        part = subscription.parts.first()
        return SubscriptionPart.objects.create(**{
            'subscription': subscription, 'type': self.half, 'activation_date': part.activation_date,
            'cancellation_date': part.cancellation_date, 'deactivation_date': part.deactivation_date, **fields})

    def surcharge(self, subscription, amount):
        return SubscriptionSurcharge.objects.create(
            subscription=subscription, amount=amount, date=subscription.activation_date, description='Zuschlag')

    def create_bills(self, year):
        for items in group_billables_by_member(get_billable_items(year)).values():
            create_bill(items, year, year.start_date)
        Bill.objects.update(published=True, notification_sent=True, paid=True)

    def assertPending(self, *expected):
        self.assertEqual([(year, set(members)) for year, members in pending_bills()],
                         [(year, set(members)) for year, members in expected])

    def test_mehrere_geschaeftsjahre(self):
        for member, year in ((self.anna, self.y2026), (self.anna, self.y2024), (self.beat, self.y2024)):
            self.subscribe(member, year)
        run, (message,) = self.run_report()
        self.assertIn('Rechnungen: 3 anstehend', message.subject)
        self.assertSections(message.body, PENDING)
        self.assertIn('- Geschäftsjahr 2024: 2 Mitglieder\n- Geschäftsjahr 2026: 1 Mitglied\n', message.body)
        self.assertNotIn('2025', message.body)
        self.assertEqual(run.result, 'Rechnungen: 3 anstehend. Mail an 1 Empfänger.')
        lines = [line[9:] for line in run.log.splitlines()]
        self.assertRegex(lines[0], r'^Anstehend: Geschäftsjahr 2024, Mitglied \d+, \d+$')
        self.assertCountEqual(re.findall(r'\d+', lines[0])[1:], [str(self.anna.pk), str(self.beat.pk)])
        self.assertEqual(lines[1], f'Anstehend: Geschäftsjahr 2026, Mitglied {self.anna.pk}')

    def test_nachtraeglich_dazugekommen(self):
        subscription = self.subscribe(self.anna, self.y2026)
        self.create_bills(self.y2026)
        self.assertSilent()
        self.add_part(subscription, activation_date=datetime.date(2026, 7, 1))
        self.assertPending((self.y2026, [self.anna]))

    def test_mehrere_bestandteile(self):
        self.add_part(self.subscribe(self.anna, self.y2026))
        self.assertEqual([len(members) for _, members in pending_bills()], [1])

    def test_zuschlag_oder_rabatt(self):
        subscription = self.subscribe(self.anna, self.y2026)
        self.create_bills(self.y2026)
        for amount in (50, -50):
            with self.subTest(amount=amount):
                self.assertPending()
                self.surcharge(subscription, amount)
                self.assertPending((self.y2026, [self.anna]))
                self.create_bills(self.y2026)

    def test_betrag_0(self):
        SubscriptionType.objects.update(price=0)
        self.subscribe(self.anna, self.y2026)
        self.assertPending((self.y2026, [self.anna]))

    def test_rechnung_erstellt(self):
        self.subscribe(self.anna, self.y2024)
        self.subscribe(self.beat, self.y2026)
        self.assertIn('Geschäftsjahr 2024', self.body())
        self.create_bills(self.y2024)
        body = self.body()
        self.assertNotIn('Geschäftsjahr 2024', body)
        self.assertIn('Geschäftsjahr 2026', body)

    def test_gleiche_mitglieder_wie_die_seite(self):
        """Fällt nach einem Update von juntagrico-billing auf, wenn die Seite anders zählt."""
        self.subscribe(self.anna, self.y2024)
        self.create_bills(self.y2024)
        self.add_part(self.subscribe(self.beat, self.y2024))
        self.surcharge(self.subscribe(self.anna, self.y2026), 20)
        self.join(self.member('Carla'), self.y2026.start_date, self.y2026.end_date)  # ohne Hauptmitglied
        self.assertPending((self.y2024, [self.beat]), (self.y2026, [self.anna]))

        reported = dict(pending_bills())
        self.client.force_login(self.user('Berta', 'is_book_keeper'))
        for year in (self.y2024, self.y2025, self.y2026):
            with self.subTest(year=year):
                session = self.client.session
                session['bills_businessyear'] = year.name
                session.save()
                context = self.client.get(reverse('jb:pending-bills-list')).context
                self.assertEqual(context['selected_year'], year)
                self.assertCountEqual([row[0] for row in context['pending_bills']], reported.get(year, []))


class UnpaidBillsTest(BillsTestBase):
    """Meldung unbezahlter Rechnungen, Angaben je Rechnung"""
    def ids(self):
        return [int(pk) for pk in re.findall(r'https?://\S+/admin/juntagrico_billing/bill/(\d+)/change/', self.body())]

    def test_grenze_von_30_tagen_auch_ohne_abo(self):
        self.bill(29)
        bill = self.bill(30)
        self.assertFalse(self.anna.subscriptionmembership_set.exists())
        self.assertEqual(self.ids(), [bill.pk])

    def test_noch_nicht_veroeffentlicht_oder_bezahlt(self):
        self.bill(published=False)
        self.bill(paid=True)
        self.assertSections(self.body(), UNPUBLISHED)

    def test_teilzahlung(self):
        bill = self.bill(amount=1200, paid_amounts=(400, 50))
        _, (message,) = self.run_report()
        self.assertIn('Rechnungen: 1 unbezahlt', message.subject)
        self.assertIn('Diese Rechnung ist seit mindestens 30 Tagen unbezahlt, offen sind insgesamt CHF 750.00:', message.body)
        self.assertIn(f'- Nr. {bill.pk}, Anna Test, {self.days(-60):%d.%m.%Y}, Geschäftsjahr Jahr A\n'
                      '  Betrag CHF 1200.00, offen CHF 750.00\n', message.body)

    def test_summe_reihenfolge_und_protokoll(self):
        bills = [self.bill(40, 750), self.bill(90, 300.5), self.bill(50, 0.1)]
        run, (message,) = self.run_report()
        self.assertIn('Diese 3 Rechnungen sind', message.body)
        self.assertIn('insgesamt CHF 1050.60:', message.body)
        order = [bills[1].pk, bills[2].pk, bills[0].pk]
        self.assertEqual(self.ids(), order)
        self.assertEqual(run.result, 'Rechnungen: 3 unbezahlt. Mail an 1 Empfänger.')
        self.assertEqual([line[9:] for line in run.log.splitlines()][:3], [f'Unbezahlt: Rechnung {pk}' for pk in order])
