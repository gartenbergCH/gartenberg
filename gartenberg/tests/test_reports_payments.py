"""Meldungen über unbezahlte Anteilscheine und Rechnungen (openspec: unpaid-items-reports)."""
import re

from juntagrico.entity.share import Share
from juntagrico_billing.models.bill import Bill, BusinessYear
from juntagrico_billing.models.payment import Payment, PaymentType

from gartenberg.tests.reports_base import ReportTestBase


class UnpaidSharesTest(ReportTestBase):
    JOB, PERMISSION = 'unpaid-shares', 'receive_unpaid_shares'

    def share(self, age=60, **fields):
        return Share.objects.create(**{'member': self.anna, 'creation_date': self.days(-age), **fields})

    def ids(self):
        return [int(pk) for pk in re.findall(r'https?://\S+/admin/juntagrico/share/(\d+)/change/', self.body())]

    def test_grenze_von_30_tagen(self):
        self.share(29)
        share = self.share(30)
        run, (message,) = self.run_report()
        self.assertIn('Unbezahlte Anteilscheine (1)', message.subject)
        self.assertIn('Dieser Anteilschein ist seit mindestens 30 Tagen unbezahlt:\n', message.body)
        self.assertRegex(message.body, (
            rf'- Nr\. {share.pk}, Anna Test, erzeugt am {self.days(-30):%d\.%m\.%Y}\n'
            rf'  https?://\S+/admin/juntagrico/share/{share.pk}/change/\n'))
        self.assertEqual(run.result, 'Unbezahlte Anteilscheine: 1. Mail an 1 Empfänger.')
        self.assertIn(f'Unbezahlt: Anteilschein {share.pk}\n', run.log)

    def test_vor_der_bezahlung_gekuendigt(self):
        self.share(cancelled_date=self.days(-5), termination_date=self.days(-5))
        self.assertSilent()

    def test_ohne_erzeugungsdatum(self):
        share = self.share(creation_date=None, number=4242)
        body = self.body()
        self.assertIn('- Nr. 4242, Anna Test, erzeugt unbekannt\n', body)
        self.assertIn(f'/share/{share.pk}/', body)

    def test_aelteste_zuerst(self):
        shares = [self.share(40), self.share(90), self.share(creation_date=None)]
        self.assertEqual(self.ids(), [share.pk for share in reversed(shares)])

    def test_bis_zur_zahlung(self):
        share = self.share()
        self.assertEqual(self.ids(), [share.pk])
        self.assertEqual(self.ids(), [share.pk])
        share.paid_date = self.today
        share.save()
        self.assertSilent()


class UnpaidBillsTest(ReportTestBase):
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
            **fields})
        # Sonst gälte die Summe der Positionen, hier 0, und schon eine Teilzahlung machte die Rechnung bezahlt
        Bill.objects.filter(pk=bill.pk).update(amount=amount)
        bill.refresh_from_db()
        for paid in paid_amounts:
            Payment.objects.create(bill=bill, type=self.payment_type, paid_date=self.today, amount=paid)
        return bill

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
        self.assertSilent()

    def test_teilzahlung(self):
        bill = self.bill(amount=1200, paid_amounts=(400, 50))
        _, (message,) = self.run_report()
        self.assertIn('Unbezahlte Rechnungen (1)', message.subject)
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
        self.assertEqual(run.result, 'Unbezahlte Rechnungen: 3. Mail an 1 Empfänger.')
        self.assertEqual([line[9:] for line in run.log.splitlines()][:3], [f'Unbezahlt: Rechnung {pk}' for pk in order])
