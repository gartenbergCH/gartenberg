from importlib import import_module

from django.apps import apps
from django.test import TestCase, override_settings
from django.urls import reverse
from juntagrico.config import Config
from juntagrico.entity.depot import Depot
from juntagrico.entity.location import Location
from juntagrico.entity.subtypes import SubscriptionBundle, SubscriptionType

from gartenberg.tests.test_assignment_amount import STORAGES

migration = import_module('gartenberg.migrations.0005_trial_types_without_membership')


class MembershipSignupTest(TestCase):
    """Beitrittserklärung im Anmeldeprozess (seit juntagrico 2.1)."""

    def test_beitrittserklaerung_ohne_anteilschein_und_jahresbeitrag(self):
        self.assertTrue(Config.membership('enable'))
        self.assertEqual(Config.membership('required_shares'), 0)
        self.assertEqual(Config.membership('fee'), 0)

    def _signup_session(self, sub_type):
        depot = Depot.objects.create(name='Depot', weekday=2, location=Location.objects.create(name='Hof'))
        session = self.client.session
        session['signup'] = {
            'main_member': {
                'last_name': 'Muster', 'first_name': 'Anna', 'addr_street': 'Weg 1', 'addr_zipcode': '5000',
                'addr_location': 'Aarau', 'phone': '062', 'mobile_phone': '', 'email': 'anna@example.com',
                'birthday': '', 'agb': 'on',
            },
            'subscriptions': {str(sub_type.id): 1},
            'extras': {},
            'depot': depot.id,
            'start_date': '2027-01-01',
            'co_members_done': True,
        }
        session.save()

    @override_settings(STORAGES=STORAGES)
    def test_eigene_texte_im_anmeldeprozess(self):
        response = self.client.get('/my/signup/')
        self.assertContains(response, 'https://gartenberg.ch/probe-mitgliedschaft/')
        self.assertContains(response, 'Betriebsreglement')
        self.assertContains(response, 'statuten.pdf')
        self.assertContains(response, '750')  # Preis eines Anteilscheins
        bundle = SubscriptionBundle.objects.create(long_name='Gemüse')
        self._signup_session(SubscriptionType.objects.create(
            name='Halb', bundle=bundle, price=1, required_assignments=0, shares=0))
        response = self.client.get(reverse('cs-start') + '?mod=1')
        self.assertContains(response, 'Momentan haben wir noch freie Plätze')
        self.assertContains(response, 'Gewünschtes Startdatum')
        self.assertNotContains(response, 'unter dem Jahr')

    def test_beitrittserklaerung_bei_probe_abo_nicht_angeboten(self):
        # Nur Probe-Varianten, die Beitrittserklärung wird übersprungen
        bundle = SubscriptionBundle.objects.create(long_name='Gemüse')
        trial = SubscriptionType.objects.create(
            name='Probe ganz', bundle=bundle, price=1, required_assignments=0, trial_days=90,
            shares=0, requires_membership=False,
        )
        self._signup_session(trial)

        response = self.client.get(reverse('cs-co-members') + '?next=1')

        self.assertRedirects(response, reverse('cs-summary'), fetch_redirect_response=False)

    def test_beitrittserklaerung_bei_regulaerem_abo_angezeigt(self):
        # Reguläre Abo-Bestandteile verlangen die Beitrittserklärung
        bundle = SubscriptionBundle.objects.create(long_name='Mehl')
        regular = SubscriptionType.objects.create(
            name='Ruch 1kg', bundle=bundle, price=1, required_assignments=0, shares=0, requires_membership=True,
        )
        self._signup_session(regular)

        response = self.client.get(reverse('cs-co-members') + '?next=1')

        self.assertRedirects(response, reverse('cs-membership'), fetch_redirect_response=False)

    def test_probe_typen_ohne_pflicht_zur_beitrittserklaerung(self):
        bundle = SubscriptionBundle.objects.create(long_name='Gemüse')
        regular = SubscriptionType.objects.create(name='Ganz', bundle=bundle, price=1, required_assignments=0)
        trial = SubscriptionType.objects.create(name='Probe ganz', bundle=bundle, price=1, required_assignments=0, trial_days=90)
        SubscriptionType.objects.update(requires_membership=True)

        migration.trial_types_without_membership(apps, None)

        regular.refresh_from_db()
        trial.refresh_from_db()
        self.assertTrue(regular.requires_membership)
        self.assertFalse(trial.requires_membership)


# Ohne collectstatic fehlt das Manifest, die Seite rendert sonst nicht
@override_settings(STORAGES={
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class SignupSummaryTest(TestCase):
    """Zusammenfassung, wenn der Anteilschein-Schritt übersprungen wurde.

    Probekorb und Hofprodukte verlangen keine Anteilscheine, juntagrico überspringt deshalb
    Schritt 11 und legt keine Anteilscheine in der Sitzung ab (Fix in juntagrico seit 2.1.2).
    """

    def test_zusammenfassung_mit_mitbezueger_ohne_anteilschein_schritt(self):
        bundle = SubscriptionBundle.objects.create(long_name='Gemüse')
        trial = SubscriptionType.objects.create(
            name='Probe ganz', bundle=bundle, price=1, required_assignments=0, trial_days=90,
            shares=0, requires_membership=False,
        )
        depot = Depot.objects.create(name='Depot', weekday=2, location=Location.objects.create(name='Hof'))

        def person(email):
            return {
                'last_name': 'Muster', 'first_name': 'Anna', 'addr_street': 'Weg 1', 'addr_zipcode': '5000',
                'addr_location': 'Aarau', 'phone': '062', 'mobile_phone': '', 'email': email,
                'birthday': '', 'agb': 'on',
            }

        session = self.client.session
        session['signup'] = {
            'main_member': person('anna@example.com'),
            'subscriptions': {str(trial.id): 1},
            'extras': {},
            'depot': depot.id,
            'start_date': '2027-01-01',
            'co_members': [person('ben@example.com')],
            'co_members_done': True,
            'membership': False,
        }
        session.save()

        self.assertRedirects(self.client.get(reverse('cs-co-members') + '?next=1'), reverse('cs-summary'))
        response = self.client.get(reverse('cs-summary'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['co_members'][0]['new_shares'], 0)
