"""Rechnungsbetrag im Admin entspricht immer der Summe der Positionen."""
import datetime

from django.contrib import admin
from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase, override_settings
from django.urls import reverse

from juntagrico_billing.models.bill import Bill, BillItem, BillItemType, BusinessYear

from gartenberg import bill_admin
from gartenberg.tests.test_assignment_amount import STORAGES, form_data, make_member


def bill_form_data(response, new_items=0):
    """Formulardaten ohne die leeren Zusatzzeilen der Inlines, dafür mit Platz für ``new_items`` neue Positionen."""
    data = form_data(response)
    for inline in response.context['inline_admin_formsets']:
        prefix = inline.formset.prefix
        extra = new_items if inline.formset.model is BillItem else 0
        data[f'{prefix}-TOTAL_FORMS'] = int(data[f'{prefix}-INITIAL_FORMS']) + extra
    return data


@override_settings(STORAGES=STORAGES)
class BillAmountAdminTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.member = make_member('Helen', 'helen@e2e-test.local')
        cls.admin_user = make_member('Karin', 'karin@e2e-test.local').user
        cls.admin_user.is_superuser = True
        cls.admin_user.is_staff = True
        cls.admin_user.save()
        cls.year = BusinessYear.objects.create(
            name='2026', start_date=datetime.date(2026, 1, 1), end_date=datetime.date(2026, 12, 31),
        )
        cls.item_type = BillItemType.objects.create(name='Diverses', booking_account='3000')
        cls.bill = Bill.objects.create(
            business_year=cls.year, member=cls.member, bill_date=datetime.date(2026, 9, 14),
            booking_date=datetime.date(2026, 9, 14),
        )
        cls.item = BillItem.objects.create(bill=cls.bill, custom_item_type=cls.item_type, amount=6.2)

    def setUp(self):
        self.client.force_login(self.admin_user)
        self.url = reverse('admin:juntagrico_billing_bill_change', args=[self.bill.pk])

    def save(self, new_items=0, **changes):
        data = bill_form_data(self.client.get(self.url), new_items)
        response = self.client.post(self.url, {**data, **changes})
        self.assertEqual(response.status_code, 302)
        self.bill.refresh_from_db()

    def test_betrag_wird_nur_angezeigt(self):
        response = self.client.get(self.url)
        self.assertNotIn('amount', response.context['adminform'].form.fields)
        self.assertContains(response, 'field-amount_f')
        self.assertContains(response, '6.20')
        self.assertContains(response, 'Summe der Rechnungspositionen')

    def test_uebermittelter_betrag_wird_ignoriert(self):
        self.save(amount='162', private_notes='Notiz')
        self.assertEqual(self.bill.private_notes, 'Notiz')
        self.assertEqual(self.bill.amount, 6.2)

    def test_geaenderte_position_aendert_betrag(self):
        self.save(**{'items-0-amount': '162'})
        self.assertEqual(self.bill.amount, 162)

    def test_neue_position_aendert_betrag(self):
        self.save(new_items=1, **{'items-1-custom_item_type': self.item_type.pk, 'items-1-amount': '155.8'})
        self.assertEqual(self.bill.items.count(), 2)
        self.assertAlmostEqual(self.bill.amount, 162)

    def test_geloeschte_position_aendert_betrag(self):
        self.save(**{'items-0-DELETE': 'on'})
        self.assertEqual(self.bill.amount, 0)

    def test_neue_rechnung_uebernimmt_summe_der_positionen(self):
        url = reverse('admin:juntagrico_billing_bill_add')
        response = self.client.post(url, {
            **bill_form_data(self.client.get(url), new_items=1),
            'business_year': self.year.pk, 'member': self.member.pk, 'amount': '162',
            'bill_date': '14.09.2026', 'booking_date': '14.09.2026',
            'items-0-custom_item_type': self.item_type.pk, 'items-0-amount': '50',
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Bill.objects.latest('pk').amount, 50)

    def test_fehlender_admin_bricht_ab(self):
        with self.assertRaises(ImproperlyConfigured):
            bill_admin.install(admin.AdminSite())
