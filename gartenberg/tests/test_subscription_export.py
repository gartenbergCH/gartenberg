import csv
import datetime
import io

from django.contrib.auth.models import Permission
from django.test import TestCase, override_settings
from django.urls import reverse

from juntagrico.entity.depot import Depot
from juntagrico.entity.location import Location
from juntagrico.entity.member import Member
from juntagrico.entity.subs import Subscription, SubscriptionPart
from juntagrico.entity.subtypes import SubscriptionBundle, SubscriptionType

TODAY = datetime.date.today()
DAY = datetime.timedelta(days=1)
HEADER = ['AboId', 'Deptname', 'Aktivierungsdatum', 'Vorname', 'Nachname', 'Inhalt']


class SubscriptionExportTest(TestCase):
    """CSV-Export der Abo-Übersicht."""

    @classmethod
    def setUpTestData(cls):
        cls.depot = Depot.objects.create(name='Aarau', weekday=2, location=Location.objects.create(name='Hof'))
        bundle = SubscriptionBundle.objects.create(long_name='Gemüse')
        cls.type = SubscriptionType.objects.create(name='Gross', bundle=bundle, required_assignments=0, price=1)
        cls.url = reverse('gartenberg-subscription-export')
        cls.admin = cls._member('Admin', 'Verwaltung')
        cls.admin.user.user_permissions.add(Permission.objects.get(codename='view_subscription'))

    @staticmethod
    def _member(first, last):
        return Member.objects.create(
            first_name=first, last_name=last, email=f'{first.lower()}@e2e-test.local',
            addr_street='x 1', addr_zipcode='5000', addr_location='Aarau', phone='1', confirmed=True)

    def _sub(self, first, last, activation=TODAY - DAY, primary=True, extra=None, cancelled=False):
        member = self._member(first, last)
        sub = Subscription.objects.create(
            depot=self.depot, activation_date=activation, start_date=activation,
            deactivation_date=TODAY - DAY if cancelled else None,
            cancellation_date=TODAY - 2 * DAY if cancelled else None)
        SubscriptionPart.objects.create(
            subscription=sub, type=self.type, activation_date=activation,
            deactivation_date=TODAY - DAY if cancelled else None,
            cancellation_date=TODAY - 2 * DAY if cancelled else None)
        if not cancelled:  # juntagrico verlangt ein Beitrittsdatum vor dem Abo-Ende
            member.join_subscription(sub, primary)
        if extra:
            extra.join_subscription(sub, False)
        return sub

    def _rows(self):
        self.client.force_login(self.admin.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        text = response.content.decode('utf-8')
        self.assertTrue(text.startswith('﻿'))
        return response, list(csv.reader(io.StringIO(text.lstrip('﻿')), delimiter=';'))

    def test_kopfzeile_dateiname_und_werte(self):
        sub = self._sub('Anna', 'Muster', activation=datetime.date(2026, 3, 1))
        response, rows = self._rows()
        self.assertEqual(rows[0], HEADER)
        self.assertEqual(rows[1][:5], [str(sub.id), 'Aarau', '2026-03-01', 'Anna', 'Muster'])
        self.assertIn('Gross', rows[1][5])
        self.assertIn(f'abos-{TODAY:%Y-%m-%d}.csv', response['Content-Disposition'])

    def test_abo_mit_weiterem_mitglied_ergibt_eine_zeile(self):
        self._sub('Anna', 'Muster', extra=self._member('Beat', 'Zweit'))
        _, rows = self._rows()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][3:5], ['Anna', 'Muster'])
        self.assertNotIn('Zweit', [c for row in rows for c in row])

    def test_abo_ohne_hauptbezueger_hat_leere_namen(self):
        sub = self._sub('Anna', 'Muster', primary=False)
        _, rows = self._rows()
        self.assertEqual(rows[1][0], str(sub.id))
        self.assertEqual(rows[1][3:5], ['', ''])

    def test_nur_aktive_abos(self):
        active = self._sub('Aktiv', 'Abo')
        self._sub('Wartet', 'Abo', activation=TODAY + 5 * DAY)
        self._sub('Beendet', 'Abo', activation=TODAY - 9 * DAY, cancelled=True)
        _, rows = self._rows()
        self.assertEqual([r[0] for r in rows[1:]], [str(active.id)])

    def test_formel_wird_entschaerft(self):
        self._sub('Anna', '=HYPERLINK("x")')
        _, rows = self._rows()
        self.assertEqual(rows[1][4], '\'=HYPERLINK("x")')

    def test_ohne_recht_403(self):
        member = self._member('Kein', 'Recht')
        self.client.force_login(member.user)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_ohne_login_redirect(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn('login', response['Location'])

    @override_settings(STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
        'staticfiles': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    })
    def test_button_auf_uebersicht(self):
        self.client.force_login(self.admin.user)
        response = self.client.get(reverse('manage-subscription'))
        self.assertContains(response, f'href="{self.url}"')
