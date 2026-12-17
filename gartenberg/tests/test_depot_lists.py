import datetime
import importlib
import re
from unittest.mock import patch

from django.apps import apps
from django.core.exceptions import ValidationError
from django.core.files.storage import InMemoryStorage
from django.core.management import call_command
from django.template.loader import get_template
from django.test import TestCase, override_settings

from juntagrico.entity.depot import Depot
from juntagrico.entity.location import Location
from juntagrico.entity.member import Member
from juntagrico.entity.subs import Subscription, SubscriptionAbsence, SubscriptionPart
from juntagrico.entity.subtypes import (
    ProductSize, SubscriptionBundle, SubscriptionBundleProductSize, SubscriptionCategory, SubscriptionProduct,
    SubscriptionType,
)

from gartenberg.depot_lists import DEPOT_LISTS
from gartenberg.models import SubscriptionTypeProductSize


@override_settings(
    DEPOT_LISTS=DEPOT_LISTS,
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
        'staticfiles': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    },
)
class DepotListsPerCategoryTest(TestCase):
    """Stellt sicher, dass die in gartenberg/depot_lists.py definierten Hofprodukte-Listen
    (Kartoffeln, Mehl, Glarner Alpkäse) generiert werden können und korrekt nach Produkt filtern."""

    @classmethod
    def setUpTestData(cls):
        location = Location.objects.create(name='Hof')
        cls.depot = Depot.objects.create(name='Hofdepot', weekday=2, location=location)
        cls.category = SubscriptionCategory.objects.create(name='Kategorie')
        cls.gemuese_sub = cls._make_subscriber('Gemüse')
        cls.kartoffeln_sub = cls._make_subscriber('Kartoffeln')
        # Absichtlich nicht-alphabetisch angelegt, damit die Sortierung nicht zufällig
        # mit der Einfügereihenfolge übereinstimmt
        cls.gemuese_zora = cls._add_subscriber_to_product('Gemüse', 'Zora')
        cls.gemuese_anna = cls._add_subscriber_to_product('Gemüse', 'anna')
        cls.gemuese_bea = cls._add_subscriber_to_product('Gemüse', 'Bea')

    @classmethod
    def _make_subscriber(cls, product_name):
        product = SubscriptionProduct.objects.create(name=product_name)
        product_size = ProductSize.objects.create(name='Normal', product=product)
        bundle = SubscriptionBundle.objects.create(long_name=f'{product_name} Abo', category=cls.category)
        SubscriptionBundleProductSize.objects.create(bundle=bundle, product_size=product_size)
        sub_type = SubscriptionType.objects.create(
            name=f'{product_name}-Typ', bundle=bundle, required_assignments=0, price=100,
        )
        today = datetime.date.today()
        member = Member.objects.create(
            first_name=product_name, last_name='Testperson', email=f'{product_name.lower()}@e2e-test.local',
            addr_street='Teststrasse 1', addr_zipcode='5000', addr_location='Aarau',
            phone='079 000 00 00', confirmed=True, reachable_by_email=False,
        )
        subscription = Subscription.objects.create(depot=cls.depot, activation_date=today, start_date=today)
        SubscriptionPart.objects.create(subscription=subscription, type=sub_type, activation_date=today)
        member.join_subscription(subscription, True)
        return subscription

    @classmethod
    def _add_subscriber_to_product(cls, product_name, first_name):
        sub_type = SubscriptionType.objects.get(name=f'{product_name}-Typ')
        today = datetime.date.today()
        member = Member.objects.create(
            first_name=first_name, last_name='Testperson',
            email=f'{first_name.lower()}@e2e-test.local',
            addr_street='Teststrasse 1', addr_zipcode='5000', addr_location='Aarau',
            phone='079 000 00 00', confirmed=True, reachable_by_email=False,
        )
        subscription = Subscription.objects.create(depot=cls.depot, activation_date=today, start_date=today)
        SubscriptionPart.objects.create(subscription=subscription, type=sub_type, activation_date=today)
        member.join_subscription(subscription, True)
        return subscription

    def test_subscriptions_sind_alphabetisch_sortiert(self):
        # Bezüger/innen je Depot alphabetisch.
        # Regression: der produktgefilterte extra_context überschreibt den Basis-Kontext von
        # juntagrico.util.depot_list.depot_list_data und verlor dabei dessen Sortierung, wodurch
        # die Personenliste pro Depot in beliebiger DB-Reihenfolge erschien.
        context = {'date': datetime.date.today()}
        gemuese_context = DEPOT_LISTS['depotlist']['extra_context'](context)
        first_names = [sub.primary_member.first_name for sub in gemuese_context['subscriptions']]
        # Sortierung case-insensitiv, wie in juntagrico
        self.assertEqual(first_names, ['anna', 'Bea', 'Gemüse', 'Zora'])

    def test_extra_context_filters_by_product(self):
        context = {'date': datetime.date.today()}

        kartoffeln_context = DEPOT_LISTS['depotlist_kartoffeln']['extra_context'](context)
        self.assertCountEqual(kartoffeln_context['subscriptions'], [self.kartoffeln_sub])
        self.assertCountEqual(kartoffeln_context['products'].values_list('name', flat=True), ['Kartoffeln'])

        # Haupt-, Depot- und Mengenübersicht bleiben wie bisher auf Gemüse beschränkt,
        # damit sie durch die Hofprodukte-Kategorien nicht überladen werden
        for list_name in ('depotlist', 'depot_overview', 'amount_overview'):
            gemuese_context = DEPOT_LISTS[list_name]['extra_context'](context)
            self.assertCountEqual(
                gemuese_context['subscriptions'],
                [self.gemuese_sub, self.gemuese_zora, self.gemuese_anna, self.gemuese_bea],
            )
            self.assertCountEqual(gemuese_context['products'].values_list('name', flat=True), ['Gemüse'])

        # Kategorien ohne Bestellungen liefern eine leere Liste statt eines Fehlers
        for list_name in ('depotlist_mehl', 'depotlist_alpkaese'):
            empty_context = DEPOT_LISTS[list_name]['extra_context'](context)
            self.assertCountEqual(empty_context['subscriptions'], [])
            self.assertCountEqual(empty_context['products'], [])

    def test_generate_depot_list_command_creates_all_category_pdfs(self):
        # juntagrico legt die PDFs im 'internal' Storage ab (juntagrico.util.pdf.internal_storage),
        # nicht im default Storage. Da dieser LazyObject-Wrapper seinen Storage beim ersten Zugriff
        # cached, lässt er sich nicht über die STORAGES-Settings umbiegen — deshalb hier ersetzen,
        # sonst würden die PDFs ins Verzeichnis internal_files/ im Repo geschrieben.
        internal_storage = InMemoryStorage()
        with patch('juntagrico.util.pdf.internal_storage', internal_storage):
            call_command('generate_depot_list', '--force', '--no-future')
        file_names = (
            'depotlist', 'depot_overview', 'amount_overview',
            'depotlist_kartoffeln', 'depotlist_mehl', 'depotlist_alpkaese', 'amount_overview_hofprodukte',
        )
        for file_name in file_names:
            self.assertTrue(internal_storage.exists(f'{file_name}.pdf'), f'{file_name}.pdf wurde nicht erzeugt')

    def test_mehl_und_alpkaese_verwenden_kompaktes_template(self):
        # Mehl (10 Produktgrössen) und Glarner Alpkäse (8) sprengen das Standard-Layout mit
        # "abgeholt"/"Tasche retour"-Spalten; Gemüse und Kartoffeln bleiben unverändert.
        self.assertEqual(DEPOT_LISTS['depotlist_mehl']['template'], 'exports/depotlist_compact.html')
        self.assertEqual(DEPOT_LISTS['depotlist_alpkaese']['template'], 'exports/depotlist_compact.html')
        self.assertEqual(DEPOT_LISTS['depotlist']['template'], 'exports/depotlist.html')
        self.assertEqual(DEPOT_LISTS['depotlist_kartoffeln']['template'], 'exports/depotlist.html')

        context = {'date': datetime.date.today(), 'depots': [self.depot], 'messages': []}
        compact_html = get_template('exports/depotlist_compact.html').render(
            context | DEPOT_LISTS['depotlist_mehl']['extra_context'](context)
        )
        self.assertNotIn('abgeholt', compact_html)

        regular_html = get_template('exports/depotlist.html').render(
            context | DEPOT_LISTS['depotlist']['extra_context'](context)
        )
        self.assertIn('abgeholt', regular_html)


@override_settings(DEPOT_LISTS=DEPOT_LISTS)
class DepotListPartStateTest(TestCase):
    """Auf einer Produktliste erscheint ein Abo nur, wenn ein Bestandteil dieses
    Produkts am Stichtag aktiv ist. Regression: bisher genügte ein aktives Abo, womit Abos mit
    nur bestelltem oder bereits deaktiviertem Mehl-Bestandteil als leere Zeile erschienen."""

    STICHTAG = datetime.date(2026, 9, 16)

    @classmethod
    def setUpTestData(cls):
        location = Location.objects.create(name='Hof')
        cls.depot = Depot.objects.create(name='Hofdepot', weekday=2, location=location)
        category = SubscriptionCategory.objects.create(name='Hofprodukte')
        gemuese = SubscriptionProduct.objects.create(name='Gemüse')
        gemuese_bundle = SubscriptionBundle.objects.create(long_name='1 Ernteanteil', category=category)
        SubscriptionBundleProductSize.objects.create(
            bundle=gemuese_bundle, product_size=ProductSize.objects.create(name='Ganz', product=gemuese),
        )
        cls.gemuese_type = SubscriptionType.objects.create(
            name='Ganz', bundle=gemuese_bundle, required_assignments=0, price=1465,
        )
        product = SubscriptionProduct.objects.create(name='Mehl')
        size = ProductSize.objects.create(name='Weizen HW 1kg', product=product)
        bundle = SubscriptionBundle.objects.create(long_name='Mehl', category=category)
        SubscriptionBundleProductSize.objects.create(bundle=bundle, product_size=size)
        cls.mehl_type = SubscriptionType.objects.create(
            name='Weizenmehl Halbweiss 1kg', bundle=bundle, required_assignments=0, price=17,
        )

    def _subscription_with_mehl_part(self, first_name, **part_dates):
        start = self.STICHTAG - datetime.timedelta(days=60)
        member = Member.objects.create(
            first_name=first_name, last_name='Testperson', email=f'{first_name.lower()}@e2e-test.local',
            addr_street='Teststrasse 1', addr_zipcode='5000', addr_location='Aarau',
            phone='079 000 00 00', confirmed=True, reachable_by_email=False,
        )
        subscription = Subscription.objects.create(depot=self.depot, activation_date=start, start_date=start)
        # Realer Fall: aktives Gemüse-Abo, zu dem Mehl bestellt wurde
        SubscriptionPart.objects.create(subscription=subscription, type=self.gemuese_type, activation_date=start)
        SubscriptionPart.objects.create(subscription=subscription, type=self.mehl_type, **part_dates)
        member.join_subscription(subscription, True)
        return subscription

    def _mehl_subscriptions(self):
        context = {'date': self.STICHTAG}
        return list(DEPOT_LISTS['depotlist_mehl']['extra_context'](context)['subscriptions'])

    def test_bestellter_bestandteil_erscheint_nicht(self):
        self._subscription_with_mehl_part('Bestellt')
        self.assertEqual(self._mehl_subscriptions(), [])

    def test_erst_nach_stichtag_aktivierter_bestandteil_erscheint_nicht(self):
        self._subscription_with_mehl_part('Spaeter', activation_date=self.STICHTAG + datetime.timedelta(days=1))
        self.assertEqual(self._mehl_subscriptions(), [])

    def test_aktiver_bestandteil_erscheint(self):
        sub = self._subscription_with_mehl_part('Aktiv', activation_date=self.STICHTAG - datetime.timedelta(days=30))
        self.assertEqual(self._mehl_subscriptions(), [sub])

    def test_gekuendigter_nicht_deaktivierter_bestandteil_erscheint(self):
        sub = self._subscription_with_mehl_part(
            'Gekuendigt',
            activation_date=self.STICHTAG - datetime.timedelta(days=30),
            cancellation_date=self.STICHTAG - datetime.timedelta(days=5),
        )
        self.assertEqual(self._mehl_subscriptions(), [sub])

    def test_gekuendigter_erst_nach_stichtag_deaktivierter_bestandteil_erscheint(self):
        sub = self._subscription_with_mehl_part(
            'Auslaufend',
            activation_date=self.STICHTAG - datetime.timedelta(days=30),
            cancellation_date=self.STICHTAG - datetime.timedelta(days=5),
            deactivation_date=self.STICHTAG + datetime.timedelta(days=10),
        )
        self.assertEqual(self._mehl_subscriptions(), [sub])

    def test_deaktivierter_bestandteil_erscheint_nicht(self):
        self._subscription_with_mehl_part(
            'Deaktiviert',
            activation_date=self.STICHTAG - datetime.timedelta(days=30),
            cancellation_date=self.STICHTAG - datetime.timedelta(days=20),
            deactivation_date=self.STICHTAG - datetime.timedelta(days=1),
        )
        self.assertEqual(self._mehl_subscriptions(), [])

    def test_zeile_zaehlt_nur_aktive_bestandteile(self):
        sub = self._subscription_with_mehl_part('Gemischt', activation_date=self.STICHTAG - datetime.timedelta(days=30))
        # zusätzlich ein bestellter und ein deaktivierter Bestandteil derselben Grösse
        SubscriptionPart.objects.create(subscription=sub, type=self.mehl_type)
        SubscriptionPart.objects.create(
            subscription=sub, type=self.mehl_type,
            activation_date=self.STICHTAG - datetime.timedelta(days=30),
            cancellation_date=self.STICHTAG - datetime.timedelta(days=20),
            deactivation_date=self.STICHTAG - datetime.timedelta(days=1),
        )
        context = {'date': self.STICHTAG, 'depots': [self.depot], 'messages': []}
        html = get_template('exports/depotlist_compact.html').render(
            context | DEPOT_LISTS['depotlist_mehl']['extra_context'](context)
        )
        self.assertEqual(html.count('Gemischt'), 1)
        self.assertRegex(html, r'Gemischt[\s\S]*?<td class="top-border left-border right-border">1</td>')


    # --- Absenzen (Abo-Unterbruch z.B. Ferienstopp) ---------------------------

    def _active_subscription(self, first_name):
        return self._subscription_with_mehl_part(first_name, activation_date=self.STICHTAG - datetime.timedelta(days=30))

    def _absence(self, subscription, start_offset, end_offset):
        SubscriptionAbsence.objects.create(
            subscription=subscription,
            start_date=self.STICHTAG + datetime.timedelta(days=start_offset),
            end_date=self.STICHTAG + datetime.timedelta(days=end_offset),
        )

    def _gemuese_subscriptions(self):
        context = {'date': self.STICHTAG}
        return list(DEPOT_LISTS['depotlist']['extra_context'](context)['subscriptions'])

    def test_abo_mit_absenz_am_stichtag_erscheint_auf_keiner_liste(self):
        sub = self._active_subscription('Ferien')
        self._absence(sub, -7, 7)
        self.assertEqual(self._mehl_subscriptions(), [])
        self.assertEqual(self._gemuese_subscriptions(), [])

    def test_absenz_gilt_am_ersten_und_letzten_tag(self):
        beginnt = self._active_subscription('Beginnt')
        self._absence(beginnt, 0, 7)
        endet = self._active_subscription('Endet')
        self._absence(endet, -7, 0)
        self.assertEqual(self._mehl_subscriptions(), [])

    def test_absenz_ausserhalb_des_stichtags_erscheint(self):
        vorbei = self._active_subscription('Vorbei')
        self._absence(vorbei, -14, -1)
        kommend = self._active_subscription('Kommend')
        self._absence(kommend, 1, 14)
        self.assertEqual(sorted(s.pk for s in self._mehl_subscriptions()), sorted([vorbei.pk, kommend.pk]))

    def test_zwei_absenzen_um_den_stichtag_herum_erscheint(self):
        # Eine Absenz endet vor, eine beginnt nach dem Stichtag: keine deckt ihn ab
        sub = self._active_subscription('Luecke')
        self._absence(sub, -14, -1)
        self._absence(sub, 1, 14)
        self.assertEqual(self._mehl_subscriptions(), [sub])

    def test_abo_mit_absenz_wird_in_der_mengenuebersicht_nicht_gezaehlt(self):
        self._active_subscription('Anwesend')
        abwesend = self._active_subscription('Abwesend')
        self._absence(abwesend, -7, 7)
        context = {'date': self.STICHTAG, 'depots': [self.depot], 'messages': []}
        html = get_template('exports/depotlist_compact.html').render(
            context | DEPOT_LISTS['depotlist_mehl']['extra_context'](context)
        )
        self.assertIn('Anwesend', html)
        self.assertNotIn('Abwesend', html)


@override_settings(DEPOT_LISTS=DEPOT_LISTS)
class DepotListProductSizeTest(TestCase):
    """Ein Bestandteil zählt nur in der Spalte seiner Produktgrösse.
    Regression: Das Paket "Mehl" enthält alle Mehl-Grössen, weshalb juntagrico jeden
    Mehl-Bestandteil in jeder Mehl-Spalte zählte (4 Bestandteile → überall eine 4)."""

    STICHTAG = datetime.date(2026, 9, 16)
    START = datetime.date(2026, 1, 1)

    @classmethod
    def setUpTestData(cls):
        location = Location.objects.create(name='Hof')
        cls.depot = Depot.objects.create(name='Hofdepot', weekday=2, location=location)
        category = SubscriptionCategory.objects.create(name='Hofprodukte')
        gemuese = SubscriptionProduct.objects.create(name='Gemüse')
        gemuese_bundle = SubscriptionBundle.objects.create(long_name='1 Ernteanteil', category=category)
        cls.gemuese_size = ProductSize.objects.create(name='Ganz', product=gemuese)
        SubscriptionBundleProductSize.objects.create(bundle=gemuese_bundle, product_size=cls.gemuese_size)
        cls.gemuese_type = SubscriptionType.objects.create(
            name='Ganz', bundle=gemuese_bundle, required_assignments=0, price=1465,
        )

        mehl = SubscriptionProduct.objects.create(name='Mehl')
        cls.mehl_bundle = SubscriptionBundle.objects.create(long_name='Mehl', category=category)
        cls.sizes = {}
        cls.types = {}
        for sort_order, (size_name, type_name) in enumerate([
            ('Weizen HW 1kg', 'Weizenmehl Halbweiss 1kg'),
            ('Weizen HW 3kg', 'Weizenmehl Halbweiss 3kg'),
            ('Weizen Ruch 1kg', 'Weizenmehl Ruch 1kg'),
            ('Dinkel HW 1kg', 'Dinkelmehl Halbweiss 1kg'),
        ]):
            size = ProductSize.objects.create(name=size_name, product=mehl, sort_order=sort_order)
            SubscriptionBundleProductSize.objects.create(bundle=cls.mehl_bundle, product_size=size)
            cls.sizes[size_name] = size
            cls.types[type_name] = SubscriptionType.objects.create(
                name=type_name, bundle=cls.mehl_bundle, required_assignments=0, price=20,
            )
        seed = importlib.import_module('gartenberg.migrations.0003_seed_subscriptiontypeproductsize').seed
        seed(apps, None)

        cls.sub = cls._subscription('Anna', [
            'Weizenmehl Halbweiss 3kg', 'Weizenmehl Halbweiss 3kg', 'Weizenmehl Ruch 1kg', 'Dinkelmehl Halbweiss 1kg',
        ])

    @classmethod
    def _subscription(cls, first_name, mehl_type_names):
        member = Member.objects.create(
            first_name=first_name, last_name='Testperson', email=f'{first_name.lower()}@e2e-test.local',
            addr_street='Teststrasse 1', addr_zipcode='5000', addr_location='Aarau',
            phone='079 000 00 00', confirmed=True, reachable_by_email=False,
        )
        subscription = Subscription.objects.create(depot=cls.depot, activation_date=cls.START, start_date=cls.START)
        SubscriptionPart.objects.create(subscription=subscription, type=cls.gemuese_type, activation_date=cls.START)
        for type_name in mehl_type_names:
            SubscriptionPart.objects.create(
                subscription=subscription, type=cls.types[type_name], activation_date=cls.START,
            )
        member.join_subscription(subscription, True)
        return subscription

    def _render_mehl_list(self):
        context = {'date': self.STICHTAG, 'depots': [self.depot], 'messages': []}
        extra_context = DEPOT_LISTS['depotlist_mehl']['extra_context'](context)
        html = get_template('exports/depotlist_compact.html').render(context | extra_context)
        return html, extra_context

    @staticmethod
    def _row_cells(html, first_name):
        row = re.search(rf'<tr class="bottom-border">\s*<td class="namecol[^>]*>[\s\S]*?{first_name}[\s\S]*?</tr>', html)
        return re.findall(r'<td class="top-border left-border[^"]*">([^<]*)</td>', row.group(0))

    @staticmethod
    def _total_cells(html):
        row = re.search(r'TOTAL:</td>([\s\S]*?)</tr>', html)
        return re.findall(r'<td>([^<]*)</td>', row.group(1))

    def test_seed_ordnet_typen_ihrer_groesse_zu(self):
        self.assertEqual(
            SubscriptionTypeProductSize.objects.get(subscription_type=self.types['Weizenmehl Halbweiss 3kg']).product_size,
            self.sizes['Weizen HW 3kg'],
        )
        self.assertEqual(SubscriptionTypeProductSize.objects.count(), 4)

    def test_menge_je_groesse_pro_abo_und_total(self):
        # Spalten in Sortierreihenfolge: Weizen HW 1kg, Weizen HW 3kg, Weizen Ruch 1kg, Dinkel HW 1kg
        html, extra_context = self._render_mehl_list()
        self.assertEqual(self._row_cells(html, 'Anna'), ['', '2', '1', '1'])
        self.assertEqual(self._total_cells(html), ['0', '2', '1', '1'])
        self.assertEqual(extra_context['messages'], [])

    def test_gemuese_ohne_zuordnung_zaehlt_wie_bisher(self):
        # Paket mit nur einer Grösse des Produkts braucht keine Zuordnung
        context = {'date': self.STICHTAG, 'depots': [self.depot], 'messages': []}
        html = get_template('exports/depotlist.html').render(
            context | DEPOT_LISTS['depotlist']['extra_context'](context)
        )
        row = re.search(r'Anna[\s\S]*?</tr>', html).group(0)
        self.assertEqual(re.findall(r'<td class="top-border left-border">([^<]*)</td>', row)[0], '1')

    def test_typ_ohne_zuordnung_wird_nicht_gezaehlt_und_gemeldet(self):
        SubscriptionTypeProductSize.objects.filter(subscription_type=self.types['Weizenmehl Ruch 1kg']).delete()
        html, extra_context = self._render_mehl_list()
        self.assertEqual(self._row_cells(html, 'Anna'), ['', '2', '', '1'])
        self.assertEqual(extra_context['messages'], [
            'Abo-Typ "Hofprodukte - Mehl-Weizenmehl Ruch 1kg" hat keine Produktgrösse auf '
            'Depotliste zugeordnet und wird nicht gezählt.',
        ])
        self.assertIn('Weizenmehl Ruch 1kg', html)

    def test_listenhinweise_aus_admin_bleiben_erhalten(self):
        context = {'date': self.STICHTAG, 'messages': ['Bitte Taschen zurückbringen']}
        extra_context = DEPOT_LISTS['depotlist_mehl']['extra_context'](context)
        self.assertEqual(extra_context['messages'], ['Bitte Taschen zurückbringen'])

    def test_einheiten_der_mengenuebersicht_zaehlen_nur_gemuese(self):
        # Das Total der Mengenübersicht zählte bisher auch die Hofprodukte, und
        # zwar je Mehl-Bestandteil die Einheiten aller Grössen im Paket (hier 4 × 4 + 1 = 17).
        context = {'date': self.STICHTAG, 'tours': [], 'tour_days': {}}
        extra_context = DEPOT_LISTS['amount_overview']['extra_context'](context)
        html = get_template('exports/amount_overview.html').render(context | extra_context)
        alle = re.search(r'<b>Alle</b></td>([\s\S]*?)</tr>', html).group(1)
        # Total, dann die Gemüse-Grösse "Ganz"
        self.assertEqual(re.findall(r'<td class="text-right">(?:<b>)?([^<]*)', alle), ['1', '1'])

    @override_settings(STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
        'staticfiles': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    })
    def test_zuordnung_im_admin_des_abo_typs_pflegbar(self):
        from django.contrib.auth.models import User
        from django.urls import reverse
        admin_user = User.objects.create_superuser('admin', 'admin@e2e-test.local', 'pw')
        # Seit juntagrico 2.0.11 verlangt der Login zu jedem User ein Member
        Member.objects.create(
            user=admin_user, first_name='Ad', last_name='Min', email='admin@e2e-test.local',
            addr_street='Teststrasse 1', addr_zipcode='5000', addr_location='Aarau',
            phone='079 000 00 00', reachable_by_email=False,
        )
        self.client.force_login(admin_user)
        response = self.client.get(
            reverse('admin:juntagrico_subscriptiontype_change', args=[self.types['Weizenmehl Ruch 1kg'].pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Produktgrösse auf Depotliste')

    def test_zuordnung_muss_im_paket_enthalten_sein(self):
        mapping = SubscriptionTypeProductSize(
            subscription_type=self.types['Weizenmehl Ruch 1kg'], product_size=self.gemuese_size,
        )
        with self.assertRaises(ValidationError):
            mapping.clean()


@override_settings(DEPOT_LISTS=DEPOT_LISTS)
class HofprodukteAmountOverviewTest(TestCase):
    """Hofprodukte Mengen Übersicht: eine Zeile je Grösse der Hofprodukte (Produkt, Grösse, Anzahl),
    gezählt wie auf den Produkt-Listen, sortiert nach Produkt und Grösse."""

    STICHTAG = datetime.date(2026, 9, 16)
    START = datetime.date(2026, 1, 1)

    @classmethod
    def setUpTestData(cls):
        location = Location.objects.create(name='Hof')
        cls.depot_a = Depot.objects.create(name='Depot A', weekday=2, location=location)
        cls.depot_b = Depot.objects.create(name='Depot B', weekday=2, location=location)
        cls.category = SubscriptionCategory.objects.create(name='Hofprodukte')
        cls.types = {}
        # Paket mit einer Grösse je Abo-Typ, Gemüse als Hauptprodukt
        cls._product('Gemüse', ['Ganz'])
        # Mehl: alle Grössen in einem Paket, Zuordnung je Abo-Typ (wie in der Produktion)
        cls._product('Mehl', ['Weizen HW 3kg', 'Weizen HW 1kg', 'dinkel Ruch 3kg', 'Dinkel HW 1kg'], one_bundle=True)
        cls._product('Kartoffeln', ['Festkochend 2.5kg'])
        cls._product('Äpfel', ['Boskoop 2kg'])
        cls._product('Glarner Alpkäse', ['Nidel 300g', 'AOP Bio 300g'], one_bundle=True)
        unsichtbar = ProductSize.objects.get(product__name='Glarner Alpkäse', name='Nidel 300g')
        unsichtbar.show_on_depot_list = False
        unsichtbar.save()

    @classmethod
    def _product(cls, product_name, size_names, one_bundle=False):
        product = SubscriptionProduct.objects.create(name=product_name)
        bundle = SubscriptionBundle.objects.create(long_name=product_name, category=cls.category)
        for size_name in size_names:
            size = ProductSize.objects.create(name=size_name, product=product)
            if not one_bundle:
                bundle = SubscriptionBundle.objects.create(
                    long_name=f'{product_name} {size_name}', category=cls.category,
                )
            SubscriptionBundleProductSize.objects.create(bundle=bundle, product_size=size)
            sub_type = SubscriptionType.objects.create(name=size_name, bundle=bundle, required_assignments=0, price=1)
            if one_bundle:
                SubscriptionTypeProductSize.objects.create(subscription_type=sub_type, product_size=size)
            cls.types[(product_name, size_name)] = sub_type

    def _subscription(self, first_name, depot, parts, **part_dates):
        member = Member.objects.create(
            first_name=first_name, last_name='Testperson', email=f'{first_name.lower()}@e2e-test.local',
            addr_street='Teststrasse 1', addr_zipcode='5000', addr_location='Aarau',
            phone='079 000 00 00', confirmed=True, reachable_by_email=False,
        )
        subscription = Subscription.objects.create(depot=depot, activation_date=self.START, start_date=self.START)
        SubscriptionPart.objects.create(
            subscription=subscription, type=self.types[('Gemüse', 'Ganz')], activation_date=self.START,
        )
        for product_size in parts:
            SubscriptionPart.objects.create(
                subscription=subscription, type=self.types[product_size],
                **(part_dates or {'activation_date': self.START}),
            )
        member.join_subscription(subscription, True)
        return subscription

    def _context(self, messages=()):
        return {'date': self.STICHTAG, 'depots': [self.depot_a, self.depot_b], 'messages': list(messages)}

    def _extra_context(self, messages=()):
        return DEPOT_LISTS['amount_overview_hofprodukte']['extra_context'](self._context(messages))

    def _counts(self):
        return {(row['product'], row['size']): row['count'] for row in self._extra_context()['rows']}

    def test_eine_zeile_je_sichtbarer_hofprodukte_groesse_sortiert(self):
        rows = [(row['product'], row['size']) for row in self._extra_context()['rows']]
        self.assertEqual(rows, [
            ('Äpfel', 'Boskoop 2kg'),
            ('Glarner Alpkäse', 'AOP Bio 300g'),
            ('Kartoffeln', 'Festkochend 2.5kg'),
            ('Mehl', 'Dinkel HW 1kg'),
            ('Mehl', 'dinkel Ruch 3kg'),
            ('Mehl', 'Weizen HW 1kg'),
            ('Mehl', 'Weizen HW 3kg'),
        ])

    def test_groesse_ohne_bezug_hat_anzahl_null(self):
        self.assertEqual(set(self._counts().values()), {0})

    def test_summe_ueber_depots_und_bestandteile(self):
        weizen_1kg = ('Mehl', 'Weizen HW 1kg')
        self._subscription('Anna', self.depot_a, [weizen_1kg, weizen_1kg, ('Kartoffeln', 'Festkochend 2.5kg')])
        self._subscription('Beat', self.depot_a, [weizen_1kg])
        self._subscription('Cleo', self.depot_b, [weizen_1kg, ('Mehl', 'Weizen HW 3kg')])
        counts = self._counts()
        self.assertEqual(counts[weizen_1kg], 4)
        self.assertEqual(counts[('Mehl', 'Weizen HW 3kg')], 1)
        self.assertEqual(counts[('Mehl', 'Dinkel HW 1kg')], 0)
        self.assertEqual(counts[('Kartoffeln', 'Festkochend 2.5kg')], 1)

    def test_nicht_aktive_bestandteile_und_absenzen_zaehlen_nicht(self):
        weizen_1kg = ('Mehl', 'Weizen HW 1kg')
        self._subscription('Bestellt', self.depot_a, [weizen_1kg], activation_date=None)
        self._subscription(
            'Deaktiviert', self.depot_a, [weizen_1kg], activation_date=self.START,
            cancellation_date=self.STICHTAG - datetime.timedelta(days=10),
            deactivation_date=self.STICHTAG - datetime.timedelta(days=1),
        )
        abwesend = self._subscription('Abwesend', self.depot_a, [weizen_1kg])
        SubscriptionAbsence.objects.create(
            subscription=abwesend, start_date=self.STICHTAG, end_date=self.STICHTAG + datetime.timedelta(days=7),
        )
        self._subscription('Aktiv', self.depot_b, [weizen_1kg])
        self.assertEqual(self._counts()[weizen_1kg], 1)

    def test_anzahl_entspricht_total_der_mehl_liste(self):
        self._subscription('Anna', self.depot_a, [('Mehl', 'Weizen HW 1kg'), ('Mehl', 'Dinkel HW 1kg')])
        self._subscription('Beat', self.depot_b, [('Mehl', 'Weizen HW 1kg'), ('Mehl', 'Weizen HW 3kg')])
        context = self._context()
        html = get_template('exports/depotlist_compact.html').render(
            context | DEPOT_LISTS['depotlist_mehl']['extra_context'](context)
        )
        # Die Mehl-Liste weist je Depot-Seite ein TOTAL aus; die Übersicht zählt über alle Depots.
        mehl_sizes = ProductSize.objects.filter(product__name='Mehl').on_depot_list().order_by('sort_order', 'pk')
        list_totals = dict.fromkeys((size.name for size in mehl_sizes), 0)
        for depot_totals in re.findall(r'TOTAL:</td>([\s\S]*?)</tr>', html):
            for size_name, total in zip(list(list_totals), re.findall(r'<td>([^<]*)</td>', depot_totals), strict=True):
                list_totals[size_name] += int(total)
        self.assertEqual(sum(list_totals.values()), 4)
        counts = self._counts()
        for size_name, total in list_totals.items():
            self.assertEqual(counts[('Mehl', size_name)], total, size_name)

    def test_nicht_zugeordneter_typ_wird_nicht_gezaehlt_und_gemeldet(self):
        SubscriptionTypeProductSize.objects.filter(subscription_type=self.types[('Mehl', 'Weizen HW 1kg')]).delete()
        self._subscription('Anna', self.depot_a, [('Mehl', 'Weizen HW 1kg')])
        extra_context = self._extra_context(messages=['Bitte Taschen zurückbringen'])
        self.assertEqual({row['count'] for row in extra_context['rows']}, {0})
        self.assertEqual(extra_context['messages'], [
            'Bitte Taschen zurückbringen',
            'Abo-Typ "Hofprodukte - Mehl-Weizen HW 1kg" hat keine Produktgrösse auf '
            'Depotliste zugeordnet und wird nicht gezählt.',
        ])

    def test_template_zeigt_tabelle_stichtag_und_hinweise(self):
        self._subscription('Anna', self.depot_a, [('Mehl', 'Weizen HW 3kg'), ('Mehl', 'Weizen HW 3kg')])
        context = self._context(messages=['Bitte Taschen zurückbringen'])
        html = get_template(DEPOT_LISTS['amount_overview_hofprodukte']['template']).render(
            context | DEPOT_LISTS['amount_overview_hofprodukte']['extra_context'](context)
        )
        self.assertIn('Hofprodukte Mengen Übersicht', html)
        self.assertIn('Stichtag 16.09.2026', html)
        self.assertIn('Erstellt am', html)
        self.assertIn('Bitte Taschen zurückbringen', html)
        header = re.findall(r'<th[^>]*>([^<]*)</th>', html)
        self.assertEqual(header, ['Produkt', 'Produktgrösse', 'Anzahl'])
        cells = re.findall(r'<td[^>]*>([^<]*)</td>', html)
        rows = [tuple(cells[i:i + 3]) for i in range(0, len(cells), 3)]
        self.assertEqual(rows[0], ('Äpfel', 'Boskoop 2kg', '0'))
        self.assertIn(('Mehl', 'Weizen HW 3kg', '2'), rows)
        self.assertEqual([row[1] for row in rows if row[0] == 'Mehl'],
                         ['Dinkel HW 1kg', 'dinkel Ruch 3kg', 'Weizen HW 1kg', 'Weizen HW 3kg'])
