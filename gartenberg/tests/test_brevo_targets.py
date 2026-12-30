"""Sollbestand der Verteilerlisten (openspec: brevo-contact-sync)."""
import datetime

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from juntagrico.entity.depot import Depot
from juntagrico.entity.location import Location
from juntagrico.entity.member import Member, SubscriptionMembership
from juntagrico.entity.share import Share
from juntagrico.entity.subs import Subscription

from gartenberg.brevo.targets import Role, load_people

TODAY = datetime.date(2026, 12, 30)


class MemberFixtures:
    """Mitglieder, Abos und Anteilscheine; Tage sind Abstände zu heute."""
    today = TODAY

    def day(self, offset):
        return None if offset is None else self.today + datetime.timedelta(days=offset)

    def member(self, first_name, last_name='Muster', email=None):
        return Member.objects.create(
            first_name=first_name, last_name=last_name, email=email or f'{first_name.lower()}@e2e-test.local',
            addr_street='Weg 1', addr_zipcode='5000', addr_location='Aarau', phone='062 111 11 11', confirmed=True)

    def subscribe(self, primary=None, *others, start=-30, end=None, join=None, leave=None):
        """Abo mit Hauptbezüger und weiteren Personen; `start=None` ist bestellt, aber nicht aktiviert."""
        depot = Depot.objects.first() or Depot.objects.create(
            name='Frick', weekday=2, location=Location.objects.create(name='Frick'))
        subscription = Subscription.objects.create(depot=depot, start_date=self.day(start or 0))
        # Hier und unten am Speichern vorbei: juntagrico verlangte sonst passende Bestandteile und Kündigungsdaten
        Subscription.objects.filter(pk=subscription.pk).update(
            activation_date=self.day(start), cancellation_date=self.day(end), deactivation_date=self.day(end),
            primary_member=primary)
        SubscriptionMembership.objects.bulk_create(
            SubscriptionMembership(
                member=member, subscription=subscription, join_date=self.day(start if join is None else join),
                leave_date=self.day(leave))
            for member in filter(None, (primary, *others)))
        return subscription

    def share(self, member, paid=-100, payback=None):
        share = Share.objects.create(member=member, value=750)
        Share.objects.filter(pk=share.pk).update(paid_date=self.day(paid), payback_date=self.day(payback))


class TargetsTest(MemberFixtures, TestCase):
    def role(self, member, offset=0):
        return load_people(self.day(offset))[member.email].role

    def assertRoles(self, member, expected):
        for offset, role in expected.items():
            with self.subTest(offset=offset):
                self.assertEqual(self.role(member, offset), role)

    def test_hauptbezueger_bestellt_und_bis_zum_letzten_tag(self):
        ordered, ending = self.member('Anna'), self.member('Beat')
        self.subscribe(ordered, start=None)
        self.subscribe(ending, end=0)
        self.assertEqual(self.role(ordered), Role.MAIN)
        self.assertRoles(ending, {0: Role.MAIN, 1: Role.INTERESTED})

    def test_nebenbezueger_am_ersten_und_letzten_tag(self):
        main, co = self.member('Anna'), self.member('Beat')
        self.subscribe(main, co, join=-5, leave=5)
        self.assertRoles(co, {-6: None, -5: Role.CO, 5: Role.CO, 6: None})
        self.assertEqual(self.role(main), Role.MAIN)

    def test_nebenbezueger_nur_im_laufenden_abo(self):
        co, waiting = self.member('Beat'), self.member('Carla')
        self.subscribe(self.member('Anna'), co, start=-5, end=5)
        self.subscribe(self.member('Doris'), waiting, start=None, join=-1)
        self.assertRoles(co, {-6: None, -5: Role.CO, 5: Role.CO, 6: Role.INTERESTED})
        self.assertEqual(self.role(waiting), None)

    def test_beendete_und_laufende_mitgliedschaft_gehoeren_nicht_zusammen(self):
        """Die Bedingungen an Mitgliedschaft und Abo gelten für dieselbe Mitgliedschaft."""
        beat = self.member('Beat')
        self.subscribe(self.member('Anna'), beat, leave=-1)
        self.subscribe(self.member('Carla'), beat, end=-1)
        self.assertEqual(self.role(beat), Role.INTERESTED)

    def test_hauptbezueger_und_mitbezueger_in_zwei_abos(self):
        anna = self.member('Anna')
        self.subscribe(anna)
        self.subscribe(self.member('Beat'), anna)
        self.assertEqual(self.role(anna), Role.MAIN)

    def test_genossenschafter_ohne_abo(self):
        anna = self.member('Anna')
        self.share(anna, paid=-5, payback=5)
        self.share(anna, paid=-5, payback=5)
        self.assertRoles(anna, {-6: None, -5: Role.NO_SUBSCRIPTION, 5: Role.NO_SUBSCRIPTION, 6: None})

    def test_unbezahlter_anteilschein(self):
        anna = self.member('Anna')
        self.share(anna, paid=None)
        self.assertIsNone(self.role(anna))

    def test_anteilschein_und_abo(self):
        main, co = self.member('Anna'), self.member('Beat')
        for member in (main, co):
            self.share(member)
        self.subscribe(main, co, end=0)
        self.assertRoles(main, {0: Role.MAIN, 1: Role.NO_SUBSCRIPTION})
        self.assertRoles(co, {0: Role.CO, 1: Role.NO_SUBSCRIPTION})

    def test_interessierte_und_wieder_ein_abo(self):
        anna = self.member('Anna')
        self.subscribe(anna, end=-1)
        self.assertEqual(self.role(anna), Role.INTERESTED)
        self.subscribe(self.member('Beat'), anna)
        self.assertEqual(self.role(anna), Role.CO)

    def test_ohne_rolle_trotzdem_mit_id(self):
        anna = self.member('Anna')
        person = load_people(TODAY)['anna@e2e-test.local']
        self.assertEqual((person.member_id, person.first_name, person.last_name, person.role),
                         (anna.pk, 'Anna', 'Muster', None))

    def test_gleich_viele_abfragen_bei_mehr_personen(self):
        def count():
            with CaptureQueriesContext(connection) as queries:
                load_people(TODAY)
            return len(queries)

        def add(first, last):
            for index in range(first, last):
                member = self.member(f'P{index}')
                self.share(member)
                self.subscribe(member)
        add(0, 2)
        few = count()
        add(2, 10)
        self.assertEqual(count(), few)
