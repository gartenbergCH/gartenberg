"""Aufzeichnung der Depotänderungen von Abos (openspec: api-depot-changes)."""
import datetime
from importlib import import_module
from unittest import mock

from django.apps import apps
from django.test import TestCase, override_settings
from django.urls import reverse
from juntagrico.entity.depot import Depot
from juntagrico.entity.location import Location
from juntagrico.entity.subs import Subscription, SubscriptionPart
from juntagrico.entity.subtypes import SubscriptionBundle, SubscriptionType

from gartenberg import depot_changes
from gartenberg.models import DepotChange
from gartenberg.tests.test_assignment_amount import STORAGES, form_data, make_member

TODAY = datetime.date.today()
START = TODAY - datetime.timedelta(days=10)


@override_settings(STORAGES=STORAGES)
class DepotChangeTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        location = Location.objects.create(name='Hof')
        cls.aarau, cls.baden, cls.brugg = (
            Depot.objects.create(name=name, weekday=2, location=location) for name in ('Aarau', 'Baden', 'Brugg'))
        cls.type = SubscriptionType.objects.create(
            name='Ganz', bundle=SubscriptionBundle.objects.create(long_name='Gemüse'), price=100,
            required_assignments=4)
        cls.member = make_member('Helen', 'helen@e2e-test.local')
        cls.admin = make_member('Karin', 'karin@e2e-test.local').user
        cls.admin.is_superuser = cls.admin.is_staff = True
        cls.admin.save()

    def sub(self, active=True, **kwargs):
        dates = {'activation_date': START} if active else {}
        sub = Subscription.objects.create(depot=self.aarau, start_date=START, **dates, **kwargs)
        SubscriptionPart.objects.create(subscription=sub, type=self.type, **dates)
        self.member.join_subscription(sub, True)
        return Subscription.objects.get(pk=sub.pk)

    def member_chooses(self, sub, depot):
        self.client.force_login(self.member.user)
        response = self.client.post(reverse('depot-change', args=[sub.pk]), {'depot': depot.pk})
        self.assertEqual(response.status_code, 200)

    def confirm(self, sub):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('manage-sub-depot-change-confirm-single', args=[sub.pk]))
        self.assertEqual(response.status_code, 302)

    def admin_saves(self, sub, **changes):
        self.client.force_login(self.admin)
        url = reverse('admin:juntagrico_subscription_change', args=[sub.pk])
        response = self.client.post(url, {**form_data(self.client.get(url)), **changes})
        self.assertEqual(response.status_code, 302)

    def assertChanges(self, sub, *expected):
        """Vergleicht (altes Depot, neues Depot, Status) aller Depotänderungen des Abos."""
        changes = [(c.old_depot, c.new_depot, c.status) for c in sub.depot_changes.all()]
        self.assertEqual(changes, list(expected))


class RecordTest(DepotChangeTestBase):
    def test_mitglied_meldet_wechsel_und_verwaltung_bestaetigt(self):
        sub = self.sub()
        self.member_chooses(sub, self.baden)
        self.assertChanges(sub, (self.aarau, self.baden, 'pending'))
        pending = sub.depot_changes.get()
        self.assertIsNotNone(pending.requested_at)

        self.confirm(sub)
        self.assertChanges(sub, (self.aarau, self.baden, 'applied'))
        applied = sub.depot_changes.get()
        self.assertEqual((applied.pk, applied.requested_at), (pending.pk, pending.requested_at))
        self.assertIsNotNone(applied.applied_at)

    def test_speichern_ohne_depotaenderung(self):
        sub = self.sub()
        self.admin_saves(sub, notes='vorher')
        self.assertChanges(sub)
        self.member_chooses(sub, self.baden)
        before = sub.depot_changes.values().get()
        self.admin_saves(sub, notes='geprüft')
        self.assertEqual(Subscription.objects.get(pk=sub.pk).notes, 'geprüft')
        self.assertEqual(sub.depot_changes.values().get(), before)

    def test_direkte_aenderung_im_admin(self):
        sub = self.sub()
        self.admin_saves(sub, depot=self.baden.pk)
        self.assertChanges(sub, (self.aarau, self.baden, 'applied'))
        self.assertIsNone(sub.depot_changes.get().requested_at)

    def test_noch_nicht_aktives_abo(self):
        sub = self.sub(active=False)
        self.member_chooses(sub, self.baden)
        self.assertChanges(sub, (self.aarau, self.baden, 'applied'))
        self.assertIsNone(sub.depot_changes.get().requested_at)

    def test_neues_abo(self):
        self.sub()
        self.assertFalse(DepotChange.objects.exists())

    def test_neues_abo_mit_zukuenftigem_depot(self):
        self.assertChanges(self.sub(future_depot=self.baden), (self.aarau, self.baden, 'pending'))

    def test_direkte_aenderung_bei_ausstehendem_wechsel(self):
        sub = self.sub()
        self.member_chooses(sub, self.baden)
        self.admin_saves(sub, depot=self.brugg.pk)
        self.assertChanges(sub, (self.brugg, self.baden, 'pending'), (self.aarau, self.brugg, 'applied'))

    def test_ausstehendes_depot_direkt_gesetzt(self):
        sub = self.sub()
        self.member_chooses(sub, self.baden)
        # Zukünftiges Depot bleibt stehen und ist damit gleich dem aktuellen
        self.admin_saves(sub, depot=self.baden.pk)
        self.assertChanges(sub, (self.aarau, self.baden, 'applied'))
        self.confirm(sub)
        self.assertChanges(sub, (self.aarau, self.baden, 'applied'))

    def test_zukuenftiges_depot_geleert(self):
        sub = self.sub()
        self.member_chooses(sub, self.baden)
        self.admin_saves(sub, future_depot='')
        self.assertChanges(sub, (self.aarau, self.baden, 'withdrawn'))
        self.assertIsNotNone(sub.depot_changes.get().withdrawn_at)

    def test_mitglied_waehlt_wieder_das_aktuelle_depot(self):
        sub = self.sub()
        self.member_chooses(sub, self.baden)
        self.member_chooses(sub, self.aarau)
        self.assertChanges(sub, (self.aarau, self.baden, 'withdrawn'))

    def test_anderes_depot_gewaehlt(self):
        sub = self.sub()
        self.member_chooses(sub, self.baden)
        self.member_chooses(sub, self.brugg)
        self.assertChanges(sub, (self.aarau, self.baden, 'withdrawn'), (self.aarau, self.brugg, 'pending'))

    def test_doppelte_bestaetigung(self):
        sub = self.sub(future_depot=self.baden)
        stale = Subscription.objects.get(pk=sub.pk)
        sub.activate_future_depot()
        stale.activate_future_depot()
        self.assertChanges(sub, (self.aarau, self.baden, 'applied'))

    def test_gleichzeitige_bestaetigung(self):
        sub = self.sub(future_depot=self.baden)
        other = Subscription.objects.get(pk=sub.pk)
        read_state = depot_changes._state

        def confirm_in_between(pk):
            """Zwischen `pre_save` und dem Speichern bestätigt ein zweiter Aufruf."""
            state = read_state(pk)
            patcher.stop()
            other.activate_future_depot()
            return state

        patcher = mock.patch('gartenberg.depot_changes._state', side_effect=confirm_in_between)
        patcher.start()
        sub.activate_future_depot()
        self.assertChanges(sub, (self.aarau, self.baden, 'applied'))

    def test_hin_und_zurueck_ergibt_je_einen_eintrag(self):
        sub = self.sub()
        for depot in (self.baden, self.aarau, self.baden):
            sub.depot = depot
            sub.save()
        self.assertChanges(sub, (self.aarau, self.baden, 'applied'), (self.baden, self.aarau, 'applied'),
                           (self.aarau, self.baden, 'applied'))

    def test_nicht_gespeichertes_depot_zaehlt_nicht(self):
        sub = self.sub()
        sub.depot = self.baden
        sub.notes = 'x'
        sub.save(update_fields=['notes'])
        self.assertChanges(sub)


class RobustnessTest(DepotChangeTestBase):
    def test_fehler_beim_aufzeichnen(self):
        for target in ('_state', '_record'):
            with self.subTest(target=target):
                sub = self.sub()
                with mock.patch(f'gartenberg.depot_changes.{target}', side_effect=RuntimeError('kaputt')), \
                        self.assertLogs('gartenberg.depot_changes', 'ERROR') as logs:
                    sub.depot = self.baden
                    sub.save()
                self.assertIn('kaputt', logs.output[0])
                self.assertEqual(Subscription.objects.get(pk=sub.pk).depot, self.baden)
                self.assertChanges(sub)
                sub.delete()

    def test_verpasste_anwendung_wird_nachgeholt(self):
        """Fehler beim Anwenden: Die Änderung gilt beim nächsten Speichern als angewendet, nicht als zurückgezogen."""
        sub = self.sub(future_depot=self.baden)
        with mock.patch('gartenberg.depot_changes._record', side_effect=RuntimeError('kaputt')), \
                self.assertLogs('gartenberg.depot_changes', 'ERROR'):
            sub.activate_future_depot()
        self.assertChanges(sub, (self.aarau, self.baden, 'pending'))
        sub.save()
        self.assertChanges(sub, (self.aarau, self.baden, 'applied'))

    def test_abo_im_admin_loeschen(self):
        sub = Subscription.objects.create(depot=self.aarau, start_date=START, future_depot=self.baden)
        self.assertTrue(DepotChange.objects.exists())
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse('admin:juntagrico_subscription_delete', args=[sub.pk]), {'post': 'yes'})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Subscription.objects.exists())
        self.assertFalse(DepotChange.objects.exists())

    def test_depot_loeschen_behaelt_den_namen(self):
        sub = self.sub(future_depot=self.baden)
        sub.activate_future_depot()
        self.aarau.delete()
        change = sub.depot_changes.get()
        self.assertIsNone(change.old_depot)
        self.assertEqual((change.old_depot_name, change.new_depot), ('Aarau', self.baden))


class SeedMigrationTest(DepotChangeTestBase):
    def test_uebernimmt_nur_ausstehende(self):
        pending = Subscription.objects.create(depot=self.aarau, future_depot=self.baden)
        Subscription.objects.create(depot=self.aarau)
        Subscription.objects.create(depot=self.aarau, future_depot=self.aarau)
        DepotChange.objects.all().delete()  # Stand vor der Einführung
        import_module('gartenberg.migrations.0014_seed_pending_depot_changes').seed_pending_depot_changes(apps, None)
        change = DepotChange.objects.get()
        self.assertEqual((change.subscription, change.status, change.requested_at), (pending, 'pending', None))
        self.assertEqual((change.old_depot_name, change.new_depot_name), ('Aarau', 'Baden'))
