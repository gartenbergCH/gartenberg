from unittest import mock

from django.core import mail
from django.test import override_settings
from juntagrico.entity.depot import DepotCoordinator

from gartenberg.models import EmailAuditLog
from gartenberg.tests.reports_base import ReportTestBase
from gartenberg.tests.test_assignment_amount import STORAGES


@override_settings(STORAGES=STORAGES)
class EmailAuditTest(ReportTestBase):
    """Versand über das echte Formular von juntagrico, damit geänderte Seiten- oder Feldnamen auffallen."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.sam = cls.superuser(cls)
        cls.sent_job = cls.job(cls, cls.today)

    def setUp(self):
        self.client.force_login(self.sam)

    def send(self, path='/email/write/', **data):
        return self.client.post(path, {
            'submit': 'Senden', 'from_email': 'private', 'subject': 'Ernte-Info', 'body': 'Text', **data})

    def assertLogged(self, groups, path='/email/write/', **data):
        EmailAuditLog.objects.all().delete()
        response = self.send(path, **data)
        self.assertRedirects(response, '/email/sent')
        log = EmailAuditLog.objects.get()
        self.assertEqual((log.recipient_groups, log.subject, log.url), (groups, 'Ernte-Info', path))
        return log

    def test_empfaengergruppen_der_rundmail(self):
        for data, groups in (
            ({'to_list': ['all']}, 'Alle'),
            ({'to_list': ['all_memberships', 'all_subscriptions', 'all_shares'], 'copy': 'on'},
             'Alle mit Mitgliedschaft, Abo-BezieherInnen, Anteilsschein-BesitzerInnen, Kopie an Absender'),
            ({'to_members': [self.anna.pk]}, 'Einzelne Mitglieder'),
            ({'to_areas': [self.area.pk], 'to_jobs': [self.sent_job.pk], 'to_depots': [self.depot.pk], 'copy': 'on'},
             'Tätigkeitsbereiche, Einsätze, Depots, Kopie an Absender'),
        ):
            with self.subTest(groups=groups):
                self.assertLogged(groups, **data)

    def test_einzelne_seiten(self):
        for path, data, groups in (
            (f'/email/to/{self.anna.pk}/', {'to_members': [self.anna.pk]}, 'Einzelne Mitglieder'),
            (f'/email/depot/{self.depot.pk}/', {'to_depot': 'on', 'copy': 'on'}, 'Depot, Kopie an Absender'),
            (f'/email/area/{self.area.pk}/', {'to_area': 'on', 'copy': 'on'}, 'Tätigkeitsbereich, Kopie an Absender'),
            (f'/email/job/{self.sent_job.pk}/', {'to_job': 'on', 'copy': 'on'}, 'Einsatz, Kopie an Absender'),
        ):
            with self.subTest(path=path):
                self.assertLogged(groups, path, **data)

    def test_absender_ist_die_adresse(self):
        self.assertEqual(self.assertLogged('Alle', to_list=['all']).sender, 'sam@e2e-test.local')
        log = self.assertLogged('Alle', to_list=['all'], from_email=self.sam.member.all_emails()[0][0])
        self.assertEqual(log.sender, 'info@gartenberg.ch')

    def test_nur_erfolgreicher_versand_wird_protokolliert(self):
        self.assertEqual(self.send(to_list=['all'], subject='').status_code, 200)  # ungültig
        self.assertEqual(self.send().status_code, 200)  # niemand ausgewählt
        self.client.get('/email/write/')
        self.client.post('/email/write/', {'members': '1_2'})  # nur Vorbefüllen
        self.client.post('/email/write/recipients/count', {'to_list': ['all'], 'submit': 'x'})
        self.assertEqual(mail.outbox, [])
        self.assertFalse(EmailAuditLog.objects.exists())

    def test_langer_betreff_wird_gekuerzt(self):
        self.send(to_list=['all'], subject='x' * 600)
        self.assertEqual(EmailAuditLog.objects.get().subject, 'x' * 500)

    def test_fehler_beim_protokollieren_wird_gemeldet(self):
        with mock.patch.object(EmailAuditLog.objects, 'create', side_effect=RuntimeError('db')), \
                self.assertLogs('gartenberg.middleware', 'ERROR'):
            response = self.send(to_list=['all'])
        self.assertRedirects(response, '/email/sent')

    def test_beschraenkte_person_sendet_an_ihr_depot(self):
        DepotCoordinator.objects.create(depot=self.depot, member=self.anna, can_contact_member=True)
        self.client.force_login(self.anna.user)
        self.assertLogged('Depot, Kopie an Absender', f'/email/depot/{self.depot.pk}/', to_depot='on', copy='on')
