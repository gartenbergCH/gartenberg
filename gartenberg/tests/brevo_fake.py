"""Nachgebildetes Brevo im Speicher für die Tests des Kontaktsyncs."""
import json
from unittest import mock

import requests
from django.test import TestCase, override_settings

from gartenberg.models import BrevoAccount
from gartenberg.tests.test_assignment_amount import STORAGES

URL = 'https://brevo.e2e-test.local/v3'
KEYS = {'gartenberg': 'geheim-gb', 'irene': 'geheim-irene'}
MAIN, CO, NO_SUBSCRIPTION, INTERESTED, MANUAL, OTHER = 11, 12, 13, 14, 15, 99
LISTS = {MAIN: 'GB Haupt', CO: 'GB Neben', NO_SUBSCRIPTION: 'GB ohne Abo', INTERESTED: 'GB Interessierte',
         MANUAL: 'GB manuell', OTHER: 'Newsletter'}


def response(status=200, body=None, headers=None):
    result = requests.Response()
    result.status_code = status
    result._content = b'' if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
    result.headers.update(headers or {})
    return result


def broken_mail():
    """Mailserver, dessen Fehlertext wie jener von SMTP eine Adresse nennt."""
    return mock.patch('django.core.mail.backends.locmem.EmailBackend.send_messages',
                      side_effect=OSError('rita@e2e-test.local'))


class FakeAccount:
    """Listen und Kontakte eines Kontos; verhält sich wie in der Brevo-Referenz beschrieben."""
    def __init__(self, lists=LISTS):
        self.lists = dict(lists)
        self.contacts = {}
        self.next_id = 1001

    def add(self, email, *list_ids, first_name='Anna', last_name='Muster', blocked=False):
        contact_id, self.next_id = self.next_id, self.next_id + 1
        self.contacts[contact_id] = {
            'id': contact_id, 'listIds': list(list_ids), 'emailBlacklisted': blocked, 'smsBlacklisted': False,
            'attributes': {'VORNAME': first_name, 'NACHNAME': last_name, 'ORT': 'Aarau'},
            **({} if email is None else {'email': email})}
        return contact_id

    def find(self, email):
        return next((contact for contact in self.contacts.values() if contact.get('email') == email), None)

    def on_list(self, list_id):
        return sorted(contact['email'] for contact in self.contacts.values() if list_id in contact['listIds'])

    def handle(self, method, path, params, body):
        if method == 'GET':
            items = [{'id': pk, 'name': name} for pk, name in self.lists.items()] if path == '/contacts/lists' \
                else list(self.contacts.values())
            page = items[params['offset']:params['offset'] + params['limit']]
            return response(200, {'count': len(items), 'lists' if path == '/contacts/lists' else 'contacts': page})
        if method == 'POST':
            if self.find(body['email'].lower()):
                return response(400, {'code': 'duplicate_parameter', 'message': f'{body["email"]} exists'})
            contact_id = self.add(body['email'].lower(), *body['listIds'])
            self.contacts[contact_id]['attributes'] = body['attributes']
            return response(201, {'id': contact_id})
        contact = self.contacts.get(int(path.rsplit('/', 1)[1]))
        if contact is None:
            return response(404, {'code': 'document_not_found', 'message': 'Contact does not exist'})
        if method == 'DELETE':
            del self.contacts[contact['id']]
        else:
            contact['attributes'].update(body.get('attributes', {}))
            contact['listIds'] = sorted(
                set(contact['listIds']) - set(body.get('unlinkListIds', [])) | set(body.get('listIds', [])))
        return response(204)


class FakeBrevo:
    """Ersetzt `requests.Session.request`. `intercept(method, path, body)` darf statt der normalen Antwort eine eigene
    zurückgeben oder eine Ausnahme auslösen."""
    def __init__(self):
        self.accounts = {name: FakeAccount() for name in KEYS}
        self.requests = []
        self.intercept = lambda method, path, body: None

    def request(self, session, method, url, params=None, json=None, **kwargs):
        assert url.startswith(URL), url
        path, key = url.removeprefix(URL), session.headers['api-key']
        self.requests.append((method, path, json))
        result = self.intercept(method, path, json)
        if result is not None:
            return result
        name = next((name for name, value in KEYS.items() if value == key), None)
        if name is None:
            return response(401, {'code': 'unauthorized', 'message': f'Key {key} not found'})
        return self.accounts[name].handle(method, path, params, json)

    @property
    def writes(self):
        return [request for request in self.requests if request[0] != 'GET']


@override_settings(BREVO_API_URL=URL, BREVO_API_KEYS=KEYS, STORAGES=STORAGES, CONTACTS={'general': 'info@e2e-test.local'})
class BrevoTestBase(TestCase):
    def setUp(self):
        self.brevo = FakeBrevo()
        self.gb, self.irene = self.brevo.accounts['gartenberg'], self.brevo.accounts['irene']
        patcher = mock.patch.object(
            requests.Session, 'request', lambda session, method, url, **kwargs: self.brevo.request(
                session, method, url, **kwargs))
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = mock.patch('gartenberg.brevo.client.time.sleep')
        self.sleep = patcher.start()
        self.addCleanup(patcher.stop)

    def set_up_account(self, account='gartenberg', **kwargs):
        interested = {} if account == 'irene' else {'interested_list': INTERESTED, 'interested_manual_list': MANUAL}
        return BrevoAccount.objects.create(**{
            'account': account, 'main_list': MAIN, 'co_list': CO, 'no_subscription_list': NO_SUBSCRIPTION, **interested,
            'delete_unlisted': account == 'gartenberg', 'active': True, **kwargs})
