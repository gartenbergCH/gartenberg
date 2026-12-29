"""Spalte «Mitgliedschaftsjahre» in der Liste der aktiven Anteilscheine."""
import datetime
import re
from unittest import mock

from django.db import connection
from django.test import SimpleTestCase
from django.test.utils import CaptureQueriesContext
from django.utils import translation

from juntagrico.entity.membership import Membership

from gartenberg.templatetags.gartenberg.membership import years_since
from gartenberg.tests.test_assignment_amount import make_member
from gartenberg.tests.test_share_loan import DAY, TODAY, ShareTestBase

COLUMN = 'Mitgliedschaftsjahre'
D = datetime.date


class YearsSinceTest(SimpleTestCase):
    def test_werte(self):
        for start, today, expected in (
            (D(2022, 3, 12), D(2026, 12, 29), '4.8'),
            (D(2022, 3, 12), D(2027, 3, 12), '5.0'),
            (D(2026, 12, 29), D(2026, 12, 29), '0.0'),
            (D(2016, 10, 17), D(2026, 12, 29), '10.2'),
            (None, D(2026, 12, 29), ''),
        ):
            with self.subTest(start=start, today=today), translation.override('de'), \
                    mock.patch('gartenberg.templatetags.gartenberg.membership.datetime') as fake:
                fake.date.today.return_value = today
                self.assertEqual(years_since(start), expected)


class MembershipYearsListTest(ShareTestBase):
    def setUp(self):
        self.login('change_share')

    def person(self, name, *memberships):
        """Mitglied mit den genannten Mitgliedschaften: je Aktivierung, Kündigung und Deaktivierung als Tage vor heute."""
        member = make_member(name, f'{name.lower()}@e2e-test.local')
        for days in memberships:
            dates = [None if d is None else TODAY - d * DAY for d in (*days, None, None)[:3]]
            Membership.objects.create(
                account=member, activation_date=dates[0], cancellation_date=dates[1], deactivation_date=dates[2])
        return member

    def years(self):
        """Id des Anteilscheins -> Inhalt der Spalte."""
        head, foot, body = self.table('manage-share')
        heads = re.findall(r'<th( class="filter")?>\s*(.*?)\s*</th>', head, re.S)
        titles = [title for _, title in heads]
        index = titles.index(COLUMN)
        self.assertEqual(titles[index - 1:index + 2], ['Kontakt', COLUMN, 'Bestellt am'])
        self.assertTrue(heads[index][0], 'Spalte ohne Filterfeld')
        self.assertEqual(titles, re.findall(r'<th>\s*(.*?)\s*</th>', foot, re.S))
        found = {}
        for row in re.findall(r'<tr>.*?</tr>', body, re.S):
            cells = re.findall(r'<td[^>]*>\s*(.*?)\s*</td>', row, re.S)
            self.assertEqual(len(cells), len(heads))
            found[int(re.search(r'share_id[^>]*>\s*(\d+)', row)[1])] = cells[index]
        return found

    def test_massgebende_mitgliedschaft(self):
        expected = {}
        for name, memberships, text in (
            ('Aktiv', [(1753,)], '4.8'),
            ('Neu', [(0,)], '0.0'),
            ('Gekuendigt', [(1753, 30)], '4.8'),
            ('Wiedereintritt', [(3000, 2000, 1900), (731,)], '2.0'),
            ('Ohne', [], ''),
            ('Beantragt', [(None,)], ''),
            ('Beendet', [(1753, 400, 300)], ''),
        ):
            expected[self.share(member=self.person(name, *memberships)).pk] = text
        self.assertEqual(self.years(), expected)

    def test_datum_des_anteilscheins_ohne_einfluss(self):
        member = self.person('Aktiv', (1753,))
        self.share(member=member, creation_date=TODAY - 900 * DAY, paid_date=TODAY - 890 * DAY)
        self.share(member=member, creation_date=TODAY - 20 * DAY)
        self.assertEqual(list(self.years().values()), ['4.8', '4.8'])

    def test_andere_listen_ohne_spalte(self):
        member = self.person('Aktiv', (1753,))
        cancelled = {'cancelled_date': TODAY - 2 * DAY, 'termination_date': TODAY - DAY}
        self.share(member=member, **cancelled)
        self.share(member=member, paid_date=None)
        self.share(member=member, **cancelled, payback_date=TODAY)
        for name, args in (('manage-share-canceled', ()), ('manage-share-unpaid', ()),
                           ('manage-share-archive', ()), ('manage-share-by-account', (member.pk,))):
            with self.subTest(name):
                head, foot, body = self.table(name, *args)
                self.assertIn('<td', body)
                self.assertNotIn(COLUMN, head + foot)

    def test_spalte_ohne_abfrage_pro_zeile(self):
        self.share(member=self.person('Person0', (100,)))
        self.table('manage-share')  # Caches (Session, ContentType) füllen
        with CaptureQueriesContext(connection) as one:
            self.assertEqual(len(self.years()), 1)
        for i in range(1, 6):
            self.share(member=self.person(f'Person{i}', *[(100 * i,)] * (i % 2)))
        with CaptureQueriesContext(connection) as many:
            self.assertEqual(len(self.years()), 6)
        self.assertEqual(self.query_count(one), self.query_count(many))
