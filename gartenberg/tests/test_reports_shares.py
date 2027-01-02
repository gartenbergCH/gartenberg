"""Meldung unbezahlter Anteilscheine (openspec: unpaid-items-reports)."""
import re

from juntagrico.entity.share import Share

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
