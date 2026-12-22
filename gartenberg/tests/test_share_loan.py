"""Flag «Ausgeliehen» am Anteilschein: Admin-Formular, Rechte und Listen der Verwaltung."""
import datetime
import re

from django.contrib.auth.models import Permission
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from juntagrico.entity.share import Share

from gartenberg.models import ShareLoan
from gartenberg.tests.test_assignment_amount import STORAGES, form_data, make_member

TODAY = datetime.date.today()
DAY = datetime.timedelta(days=1)
CHECKBOX = 'share_loan-0-borrowed'


def is_borrowed(share):
    return ShareLoan.objects.filter(share=share, borrowed=True).exists()


@override_settings(STORAGES=STORAGES)
class ShareLoanTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.member = make_member('Helen', 'helen@e2e-test.local')
        cls.user = make_member('Karin', 'karin@e2e-test.local').user
        cls.user.is_staff = True
        cls.user.save()

    def login(self, *codenames):
        """Meldet eine Person im Admin an, die nur die genannten Rechte hat."""
        self.user.user_permissions.set(Permission.objects.filter(
            content_type__app_label='juntagrico', codename__in=codenames))
        self.client.force_login(self.user)

    def share(self, borrowed=None, **kwargs):
        """`borrowed=None`: Flag nie erfasst (kein Datensatz)."""
        share = Share.objects.create(member=self.member, **{'paid_date': TODAY - 10 * DAY, **kwargs})
        if borrowed is not None:
            ShareLoan.objects.create(share=share, borrowed=borrowed)
        return share


class ShareLoanAdminTest(ShareLoanTestBase):
    def url(self, share):
        return reverse('admin:juntagrico_share_change', args=[share.pk])

    def checkbox(self, response):
        """Das Formular der einzigen Zeile im Block «Ausleihe»."""
        formset, = [i.formset for i in response.context['inline_admin_formsets'] if i.formset.model is ShareLoan]
        self.assertEqual(len(formset.forms), 1)
        self.assertContains(response, f'name="{CHECKBOX}"')
        return formset.forms[0]['borrowed'].value()

    def save(self, url, borrowed, **changes):
        data = {**form_data(self.client.get(url)), **changes}
        data.pop(CHECKBOX, None)
        if borrowed:
            data[CHECKBOX] = 'on'
        self.assertEqual(self.client.post(url, data).status_code, 302)

    def test_setzen_und_entfernen(self):
        self.login('change_share')
        share = self.share()
        self.assertFalse(self.checkbox(self.client.get(self.url(share))))
        self.save(self.url(share), True)
        self.assertTrue(is_borrowed(share))
        self.assertTrue(self.checkbox(self.client.get(self.url(share))))
        self.save(self.url(share), False)
        self.assertFalse(is_borrowed(share))
        self.assertFalse(self.checkbox(self.client.get(self.url(share))))

    def test_beim_erfassen_setzen(self):
        self.login('add_share', 'view_share')
        self.save(reverse('admin:juntagrico_share_add'), True, member=self.member.pk)
        self.assertTrue(is_borrowed(Share.objects.get()))

    def test_speichern_ohne_flag_legt_keinen_datensatz_an(self):
        self.login('change_share')
        share = self.share()
        self.save(self.url(share), False, notes='geprüft')
        share.refresh_from_db()
        self.assertEqual(share.notes, 'geprüft')
        self.assertFalse(ShareLoan.objects.exists())

    def test_nur_ansehen_ist_schreibgeschuetzt(self):
        self.login('view_share')
        for borrowed, icon in ((None, 'icon-no'), (False, 'icon-no'), (True, 'icon-yes')):
            with self.subTest(borrowed=borrowed):
                response = self.client.get(self.url(self.share(borrowed)))
                self.assertContains(response, 'Ausgeliehen')
                self.assertContains(response, icon)
                self.assertNotContains(response, f'name="{CHECKBOX}"')
        share = self.share(borrowed=True)
        self.client.post(self.url(share), {
            'share_loan-TOTAL_FORMS': 1, 'share_loan-INITIAL_FORMS': 1,
            'share_loan-0-id': share.share_loan.pk, 'share_loan-0-share': share.pk})
        self.assertTrue(is_borrowed(share))

    def test_kuendigung_und_rueckzahlung_behalten_das_flag(self):
        share = self.share(borrowed=True)
        share.cancel(TODAY - 2 * DAY, TODAY - DAY)
        share.payback(TODAY)
        share.refresh_from_db()
        self.assertEqual((share.state, share.payback_date), ('paidback', TODAY))
        self.assertTrue(is_borrowed(share))

    def test_loeschen(self):
        self.login('change_share', 'delete_share')
        share = self.share(borrowed=True)
        response = self.client.post(reverse('admin:juntagrico_share_delete', args=[share.pk]), {'post': 'yes'})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Share.objects.exists())
        self.assertFalse(ShareLoan.objects.exists())


class ShareLoanListTest(ShareLoanTestBase):
    CANCELLED = {'cancelled_date': TODAY - 2 * DAY, 'termination_date': TODAY - DAY}
    LISTS = {'manage-share': {}, 'manage-share-canceled': CANCELLED}

    def table(self, name, *args):
        response = self.client.get(reverse(name, args=args))
        self.assertEqual(response.status_code, 200)
        table = re.search(r'<table id="filter-table".*?</table>', response.content.decode(), re.S)[0]
        return [re.search(rf'<{part}>.*?</{part}>', table, re.S)[0] for part in ('thead', 'tfoot', 'tbody')]

    def test_spalte_mit_ja_und_nein(self):
        self.login('change_share')
        for name, dates in self.LISTS.items():
            with self.subTest(name):
                Share.objects.all().delete()
                expected = {self.share(borrowed, **dates).pk: text
                            for borrowed, text in ((True, 'ja'), (False, 'nein'), (None, 'nein'))}
                head, foot, body = self.table(name)
                heads = re.findall(r'<th( class="filter")?>\s*(.*?)\s*</th>', head, re.S)
                index = [text for _, text in heads].index('Ausgeliehen')
                self.assertTrue(heads[index][0], 'Spalte ohne Filterfeld')
                self.assertEqual([text for _, text in heads], re.findall(r'<th>\s*(.*?)\s*</th>', foot, re.S))
                found = {}
                for row in re.findall(r'<tr>.*?</tr>', body, re.S):
                    cells = re.findall(r'<td[^>]*>\s*(.*?)\s*</td>', row, re.S)
                    self.assertEqual(len(cells), len(heads))
                    found[int(re.search(r'share_id[^>]*>\s*(\d+)', row)[1])] = cells[index]
                self.assertEqual(found, expected)

    def test_aktionen_der_gekuendigten_bleiben(self):
        self.login('change_share')
        share = self.share(borrowed=True, **self.CANCELLED)
        response = self.client.get(reverse('manage-share-canceled'))
        self.assertContains(response, reverse('manage-share-payout-single', args=[share.pk]))
        self.assertContains(response, reverse('share-pain001'))

    def test_andere_listen_ohne_spalte(self):
        self.login('change_share')
        self.share(borrowed=True)
        self.share(borrowed=True, paid_date=None)
        self.share(borrowed=True, **self.CANCELLED, payback_date=TODAY)
        for name, args in (('manage-share-unpaid', ()), ('manage-share-archive', ()),
                           ('manage-share-by-account', (self.member.pk,))):
            with self.subTest(name):
                head, _, body = self.table(name, *args)
                self.assertIn('<td', body)
                self.assertNotIn('Ausgeliehen', head)

    @staticmethod
    def query_count(queries):
        # juntagrico prüft in jeder Mitgliederzeile, ob die Person imitieren darf; das hängt nicht an der Spalte
        return len([q for q in queries if 'impersonators' not in q['sql']])

    def test_spalte_ohne_abfrage_pro_zeile(self):
        self.login('change_share')
        for name, dates in self.LISTS.items():
            with self.subTest(name):
                Share.objects.all().delete()
                self.share(**dates)
                self.table(name)  # Caches (Session, ContentType) füllen
                with CaptureQueriesContext(connection) as one:
                    self.table(name)
                for borrowed in (True, False, None, True, None):
                    self.share(borrowed, **dates)
                with CaptureQueriesContext(connection) as many:
                    self.table(name)
                self.assertEqual(self.query_count(one), self.query_count(many))

    def test_berechtigung(self):
        for name in self.LISTS:
            with self.subTest(name):
                self.login('view_share')
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)
                self.login()
                self.assertEqual(self.client.get(reverse(name)).status_code, 403)
