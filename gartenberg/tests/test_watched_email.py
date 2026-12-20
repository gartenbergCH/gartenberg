import datetime
from unittest import mock

from django.contrib import admin
from django.core import mail
from django.core.exceptions import ValidationError
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone

from gartenberg.admin import WatchedEmailLogAdmin
from gartenberg.mail_backend import WatchedEmailBackend
from gartenberg.models import WatchedEmailAddress, WatchedEmailLog

SMTP_SEND = 'django.core.mail.backends.smtp.EmailBackend.send_messages'


def msg(to=(), cc=(), bcc=(), subject='Ernte-Info', body='Geheimer Text'):
    m = mail.EmailMessage(subject, body, 'info@gartenberg.ch', list(to), list(bcc), cc=list(cc))
    m.attach('a.txt', 'x', 'text/plain')
    return m


def send(*messages):
    return WatchedEmailBackend().send_messages(list(messages))


@mock.patch(SMTP_SEND, return_value=1)
class WatchedEmailBackendTest(TestCase):
    def setUp(self):
        WatchedEmailAddress.objects.create(address='max@example.com')

    def test_to_mit_name_und_grossschreibung(self, smtp):
        send(msg(to=['Max <MAX@example.com>', 'other@example.com']))
        log = WatchedEmailLog.objects.get()
        self.assertEqual((log.address, log.role, log.sender, log.subject, log.status),
                         ('max@example.com', 'to', 'info@gartenberg.ch', 'Ernte-Info', 'sent'))
        smtp.assert_called_once()

    def test_cc_und_bcc(self, smtp):
        send(msg(to=['x@example.com'], cc=['max@example.com'], bcc=['max@example.com']))
        self.assertEqual(set(WatchedEmailLog.objects.values_list('role', flat=True)), {'cc', 'bcc'})

    def test_mehrere_beobachtete(self, smtp):
        WatchedEmailAddress.objects.create(address='b@example.com')
        send(msg(to=['max@example.com', 'b@example.com']))
        self.assertEqual(WatchedEmailLog.objects.count(), 2)

    def test_nicht_beobachtet(self, smtp):
        send(msg(to=['c@example.com']))
        self.assertEqual(WatchedEmailLog.objects.count(), 0)

    def test_keine_beobachteten_adressen(self, smtp):
        WatchedEmailAddress.objects.all().delete()
        send(msg(to=['max@example.com']))
        self.assertEqual(WatchedEmailLog.objects.count(), 0)
        smtp.assert_called_once()

    def test_kein_inhalt_im_eintrag(self, smtp):
        send(msg(to=['max@example.com', 'other@example.com']))
        log = WatchedEmailLog.objects.get()
        dump = ' '.join(str(getattr(log, f.name)) for f in log._meta.fields)
        self.assertNotIn('Geheimer Text', dump)
        self.assertNotIn('other@example.com', dump)
        self.assertNotIn('a.txt', dump)

    def test_versandfehler(self, smtp):
        smtp.side_effect = OSError('Server weg')
        with self.assertRaises(OSError):
            send(msg(to=['max@example.com']))
        log = WatchedEmailLog.objects.get()
        self.assertEqual((log.status, log.error), ('error', 'Server weg'))

    def test_rueckgabewert_null_ist_fehler(self, smtp):
        smtp.return_value = 0
        self.assertEqual(send(msg(to=['max@example.com'])), 0)
        self.assertEqual(WatchedEmailLog.objects.get().status, 'error')

    def test_logfehler_verhindert_versand_nicht(self, smtp):
        with mock.patch.object(WatchedEmailLog, 'record', side_effect=RuntimeError('db')):
            with self.assertLogs('gartenberg.mail_backend', 'ERROR'):
                self.assertEqual(send(msg(to=['max@example.com'])), 1)
        smtp.assert_called_once()

    @override_settings(DEBUG=True, WHITELIST_EMAILS=['ok@example.com'])
    def test_whitelist_gefilterte_adresse_ohne_eintrag(self, smtp):
        send(msg(to=['max@example.com', 'ok@example.com']))
        self.assertEqual(WatchedEmailLog.objects.count(), 0)

    def test_aufbewahrung_90_tage(self, smtp):
        old = WatchedEmailLog.record('max@example.com', 'to', 's', 'alt', 'sent')
        WatchedEmailLog.objects.filter(pk=old.pk).update(timestamp=timezone.now() - datetime.timedelta(days=91))
        send(msg(to=['max@example.com']))
        self.assertEqual(list(WatchedEmailLog.objects.values_list('subject', flat=True)), ['Ernte-Info'])


class WatchedEmailAddressTest(TestCase):
    def test_normalisiert_und_eindeutig(self):
        WatchedEmailAddress.objects.create(address='Max@Example.com')
        self.assertEqual(WatchedEmailAddress.objects.get().address, 'max@example.com')
        with self.assertRaises(ValidationError):
            WatchedEmailAddress(address='MAX@example.com').full_clean()


class WatchedEmailLogAdminTest(TestCase):
    def test_nicht_aenderbar(self):
        model_admin = WatchedEmailLogAdmin(WatchedEmailLog, admin.site)
        request = RequestFactory().get('/')
        self.assertFalse(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_change_permission(request))

    def test_suche_nach_adresse(self):
        WatchedEmailLog.record('max@example.com', 'to', 's', 'A', 'sent')
        WatchedEmailLog.record('b@example.com', 'to', 's', 'B', 'sent')
        model_admin = WatchedEmailLogAdmin(WatchedEmailLog, admin.site)
        request = RequestFactory().get('/', {'q': 'max@'})
        found, _ = model_admin.get_search_results(request, WatchedEmailLog.objects.all(), 'max@')
        self.assertEqual([log.address for log in found], ['max@example.com'])
