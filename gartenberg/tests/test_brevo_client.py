"""Zugriff auf die Brevo-API (openspec: brevo-contact-sync)."""
from unittest import mock

import requests
from django.test import SimpleTestCase, override_settings

from gartenberg.brevo.client import BrevoClient, BrevoError
from gartenberg.tests.brevo_fake import URL, response

KEY, EMAIL = 'xkeysib-geheim', 'anna@e2e-test.local'


def contact(pk, **kwargs):
    return {'id': pk, 'email': f'a{pk}@e2e-test.local', 'listIds': [1], 'emailBlacklisted': False, 'attributes': {}, **kwargs}


@override_settings(BREVO_API_URL=URL)
class ClientTest(SimpleTestCase):
    def setUp(self):
        patcher = mock.patch('requests.Session.send')
        self.send = patcher.start()
        self.addCleanup(patcher.stop)
        patcher = mock.patch('gartenberg.brevo.client.time.sleep')
        self.sleep = patcher.start()
        self.addCleanup(patcher.stop)
        self.client_ = BrevoClient(KEY)

    def answer(self, *responses):
        self.send.side_effect = responses

    def sent(self):
        return [call.args[0] for call in self.send.call_args_list]

    def waits(self):
        return [call.args[0] for call in self.sleep.call_args_list]

    def assertFails(self, func, *args, text=None, **kwargs):
        with self.assertRaises(BrevoError) as caught:
            func(*args, **kwargs)
        for secret in (KEY, EMAIL):
            self.assertNotIn(secret, str(caught.exception))
        self.assertIsNone(caught.exception.__cause__)
        if text:
            self.assertEqual(str(caught.exception), text)
        return caught.exception

    def test_kontakte_ueber_mehrere_seiten(self):
        self.answer(response(200, {'count': 3, 'contacts': [contact(1), contact(2)]}),
                    response(200, {'count': 3, 'contacts': [contact(3)]}))
        self.assertEqual([c.id for c in self.client_.contacts()], [1, 2, 3])
        self.assertEqual([request.url for request in self.sent()], [
            f'{URL}/contacts?limit=500&offset={offset}&sort=asc' for offset in (0, 2)])
        self.assertEqual(self.sent()[0].headers['api-key'], KEY)

    def test_felder_eines_kontakts(self):
        self.answer(response(200, {'count': 3, 'contacts': [
            contact(1, email='Anna@E2E-test.local', attributes={'VORNAME': 'Anna', 'NACHNAME': 'Muster'}, listIds=[3, 4],
                    emailBlacklisted=True),
            contact(2, email=None, attributes={'VORNAME': None}),
            contact(3, email='41791234567@mailin-sms.com')]}))
        anna, without, sms = self.client_.contacts()
        self.assertEqual((anna.email, anna.first_name, anna.last_name, anna.list_ids, anna.blocked, anna.has_address),
                         (EMAIL, 'Anna', 'Muster', {3, 4}, True, True))
        self.assertEqual((without.email, without.first_name, without.has_address, sms.has_address), ('', '', False, False))
        self.assertEqual(anna.url, 'https://app.brevo.com/contact/index/1')

    def test_listen(self):
        self.answer(response(200, {'count': 1, 'lists': [{'id': 7, 'name': 'Haupt'}]}), response(200, {'count': 0}))
        self.assertEqual(self.client_.lists(), {7: 'Haupt'})
        self.assertEqual(self.client_.lists(), {})

    def test_unterwegs_hinzugekommener_kontakt(self):
        self.answer(response(200, {'count': 2, 'contacts': [contact(1)]}),
                    response(200, {'count': 3, 'contacts': [contact(2), contact(3)]}))
        self.assertEqual(len(self.client_.contacts()), 3)

    def test_geaenderte_anzahl_bricht_ab(self):
        cases = {
            'gelöscht': [{'count': 3, 'contacts': [contact(1), contact(2)]}, {'count': 2, 'contacts': []}],
            'doppelt': [{'count': 3, 'contacts': [contact(1), contact(2)]}, {'count': 3, 'contacts': [contact(2)]}],
            'zu wenig': [{'count': 3, 'contacts': [contact(1)]}, {'count': 3, 'contacts': []}],
        }
        for name, (first, second) in cases.items():
            with self.subTest(name):
                self.answer(response(200, first), response(200, second))
                if name == 'gelöscht':
                    # Gelesen sind genau die verbleibenden zwei: Das ist in Ordnung
                    self.assertEqual(len(self.client_.contacts()), 2)
                else:
                    self.assertFails(self.client_.contacts)

    def test_unerwartete_antwort(self):
        for body in (b'<html>', {'contacts': []}, [], {'count': 1, 'contacts': [{'id': 1}]}):
            with self.subTest(body=body):
                self.answer(response(200, body))
                self.assertFails(self.client_.contacts, text='GET /contacts: unerwartete Antwort')

    def test_lesen_wird_bei_stoerung_zweimal_wiederholt(self):
        ok = response(200, {'count': 0, 'contacts': []})
        for trouble in (requests.ConnectionError('x'), requests.ReadTimeout('x'), response(503)):
            with self.subTest(trouble=trouble):
                self.sleep.reset_mock()
                self.answer(trouble, trouble, ok)
                self.assertEqual(self.client_.contacts(), [])
                self.assertEqual(self.waits(), [0.5, 1])
        self.answer(*[requests.ConnectionError('x')] * 3)
        self.assertFails(self.client_.contacts, text='GET /contacts: ConnectionError')

    def test_schreiben_wird_nicht_wiederholt(self):
        for trouble in (requests.ReadTimeout('x'), response(500)):
            self.send.reset_mock()
            self.answer(trouble)
            error = self.assertFails(self.client_.delete, 5)
            self.assertFalse(error.concerns_contact)
            self.assertEqual(self.send.call_count, 1)

    def test_limite_wird_einmal_abgewartet(self):
        for header, wait in (({'x-sib-ratelimit-reset': '7'}, 7), ({'x-sib-ratelimit-reset': '3600'}, 60), ({}, 1)):
            with self.subTest(header=header):
                self.sleep.reset_mock()
                self.answer(response(429, headers=header), response(204))
                self.client_.delete(5)
                self.assertEqual(self.waits(), [wait])
        self.answer(response(429), response(429))
        self.assertFalse(self.assertFails(self.client_.delete, 5).concerns_contact)

    def test_ungeduldig_ohne_warten(self):
        client = BrevoClient(KEY, timeout=10, patient=False)
        for trouble in (requests.ReadTimeout('x'), response(503), response(429)):
            self.answer(trouble)
            self.assertFails(client.lists)
        self.sleep.assert_not_called()
        self.assertEqual(self.send.call_args.kwargs['timeout'], 10)

    def test_weiterleitung_wird_nicht_verfolgt(self):
        self.answer(response(302, headers={'location': 'http://anderswo.e2e-test.local/'}))
        self.assertFalse(self.assertFails(self.client_.delete, 5).concerns_contact)
        self.assertEqual(self.send.call_count, 1)
        self.assertFalse(self.send.call_args.kwargs['allow_redirects'])

    def test_zeitlimite(self):
        self.answer(response(204))
        self.client_.delete(5)
        self.assertEqual(self.send.call_args.kwargs['timeout'], 30)

    def test_anlegen(self):
        self.answer(response(201, {'id': 21}), response(201))
        self.assertEqual(self.client_.create(EMAIL, 'Anna', 'Müller', 7), 21)
        self.assertIsNone(self.client_.create(EMAIL, 'Anna', 'Müller', 7))
        request = self.sent()[0]
        self.assertEqual((request.method, request.url), ('POST', f'{URL}/contacts'))
        self.assertJSONEqual(request.body, {
            'email': EMAIL, 'attributes': {'VORNAME': 'Anna', 'NACHNAME': 'Müller'}, 'listIds': [7]})

    def test_aendern_schickt_nur_unterschiede(self):
        self.answer(response(204), response(204))
        self.client_.update(5, {'VORNAME': 'Anna'}, add={7}, remove={9, 8})
        self.client_.update(5, remove={8})
        first, second = self.sent()
        self.assertEqual((first.method, first.url), ('PUT', f'{URL}/contacts/5'))
        self.assertJSONEqual(first.body, {'attributes': {'VORNAME': 'Anna'}, 'listIds': [7], 'unlinkListIds': [8, 9]})
        self.assertJSONEqual(second.body, {'unlinkListIds': [8]})
        for request in (first, second):
            self.assertNotIn(b'email', request.body)

    def test_fehlertext_ohne_adresse_und_schluessel(self):
        self.answer(response(400, {'code': 'invalid_parameter', 'message': f'{EMAIL} is invalid'}),
                    response(400, {'code': f'Contact {EMAIL} not found'}), response(401, b'<html>'))
        error = self.assertFails(self.client_.create, EMAIL, 'A', 'M', 7, text='POST /contacts: 400 invalid_parameter')
        self.assertTrue(error.concerns_contact)
        self.assertFails(self.client_.create, EMAIL, 'A', 'M', 7, text='POST /contacts: 400')
        self.assertFalse(self.assertFails(self.client_.delete, 5, text='DELETE /contacts/5: 401').concerns_contact)

    def test_unbrauchbarer_schluessel(self):
        """requests nennt den Schlüssel in der Ausnahme, wenn er als Header ungültig ist."""
        with self.assertRaises(BrevoError) as caught:
            BrevoClient(f'{KEY}\nX: y').lists()
        self.assertNotIn(KEY, str(caught.exception))
