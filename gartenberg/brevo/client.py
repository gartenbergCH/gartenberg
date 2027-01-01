"""Zugriff auf die Brevo-API, soweit der Kontaktsync sie braucht (https://developers.brevo.com/reference)."""
import re
import time
from dataclasses import dataclass

import requests
from django.conf import settings

FIRST_NAME, LAST_NAME = 'VORNAME', 'NACHNAME'  # Attribute in beiden Konten
SMS_DOMAIN = '@mailin-sms.com'  # Ersatzadresse, die Brevo einem Kontakt mit blosser Telefonnummer gibt


class BrevoError(Exception):
    """Fehlgeschlagene Anfrage. Der Text nennt weder Schlüssel noch E-Mail-Adresse, auch nicht Brevos `message`."""
    def __init__(self, request, reason, status=None):
        super().__init__(f'{request}: {reason}')
        self.status = status

    @property
    def concerns_contact(self):
        """Ob Brevo nur diese eine Änderung ablehnt, statt nicht erreichbar zu sein oder den Schlüssel abzuweisen."""
        return self.status is not None and 400 <= self.status < 500 and self.status not in (401, 403, 429)


@dataclass(frozen=True)
class Contact:
    id: int
    email: str  # klein geschrieben, leer ohne Adresse
    first_name: str
    last_name: str
    list_ids: frozenset[int]
    blocked: bool

    @property
    def has_address(self):
        return bool(self.email) and not self.email.endswith(SMS_DOMAIN)

    @property
    def url(self):
        return f'https://app.brevo.com/contact/index/{self.id}'

    @classmethod
    def from_json(cls, data):
        attributes = data.get('attributes') or {}
        return cls(
            id=data['id'], email=(data.get('email') or '').strip().lower(),
            first_name=str(attributes.get(FIRST_NAME) or ''), last_name=str(attributes.get(LAST_NAME) or ''),
            list_ids=frozenset(data['listIds']), blocked=data['emailBlacklisted'])


class BrevoClient:
    """Ein Konto bei Brevo.

    Lesende Anfragen werden bei Störungen wiederholt, schreibende nicht: Bei ihnen ist offen, ob sie noch ausgeführt
    wurden. `patient=False` verzichtet auf jedes Warten, damit eine Seite keinen Webprozess blockiert.
    """
    RETRY_DELAYS = (0.5, 1)
    MAX_RATE_LIMIT_WAIT = 60

    def __init__(self, api_key, timeout=30, patient=True):
        self._url = settings.BREVO_API_URL
        self._timeout = timeout
        self._patient = patient
        self._session = requests.Session()
        self._session.headers['api-key'] = api_key

    def lists(self):
        """Namen aller Listen nach ihrer Nummer."""
        return self._read_all('lists', '/contacts/lists', 50, lambda data: (data['id'], data['name']))

    def contacts(self):
        return list(self._read_all(
            'contacts', '/contacts', 500, lambda data: (data['id'], Contact.from_json(data))).values())

    def create(self, email, first_name, last_name, list_id):
        """Legt den Kontakt an und gibt seine Id zurück."""
        response = self._request('POST', '/contacts', json={
            'email': email, 'attributes': {FIRST_NAME: first_name, LAST_NAME: last_name}, 'listIds': [list_id]})
        try:
            return response.json().get('id')
        except (ValueError, AttributeError):
            return None  # angelegt ist er trotzdem

    def update(self, contact_id, attributes=None, add=(), remove=()):
        """Ändert nur das Angegebene. Die E-Mail-Adresse gehört nie dazu: Brevo höbe damit eine Blockierung auf."""
        body = {'attributes': attributes, 'listIds': sorted(add), 'unlinkListIds': sorted(remove)}
        self._request('PUT', f'/contacts/{contact_id}', json={key: value for key, value in body.items() if value})

    def delete(self, contact_id):
        self._request('DELETE', f'/contacts/{contact_id}')

    def _read_all(self, key, path, limit, parse):
        """Liest alle Seiten; bricht ab, wenn sie zusammen nicht die gemeldete Anzahl ergeben."""
        items, offset = {}, 0
        while True:
            # Aufsteigend, damit unterwegs Hinzugekommenes am Schluss steht und nichts verschiebt
            response = self._request('GET', path, params={'limit': limit, 'offset': offset, 'sort': 'asc'})
            try:
                data = response.json()
                count, page = data['count'], data.get(key) or []
                items.update(parse(entry) for entry in page)
            except (ValueError, KeyError, TypeError, AttributeError):
                raise BrevoError(f'GET {path}', 'unerwartete Antwort') from None
            offset += len(page)
            if not page or offset >= count:
                break
        if len(items) != count:
            raise BrevoError(f'GET {path}', f'{len(items)} statt {count} Einträge gelesen')
        return items

    def _request(self, method, path, **kwargs):
        delays = list(self.RETRY_DELAYS) if self._patient and method == 'GET' else []
        may_wait = self._patient
        while True:
            response, error = self._attempt(method, path, **kwargs)
            if error is None:
                return response
            if error.status == 429 and may_wait:
                may_wait = False
                time.sleep(self._rate_limit_wait(response))
                continue
            if not delays or (error.status is not None and error.status < 500):
                raise error  # ohne Ursache, deren Text den Schlüssel enthalten kann (requests.InvalidHeader)
            time.sleep(delays.pop(0))

    def _attempt(self, method, path, **kwargs):
        """Ein einzelner Versuch: Antwort (None, wenn keine kam) und Fehler (None bei Erfolg)."""
        try:
            # Keine Weiterleitung: Der Schlüssel steckt in einem eigenen Header, den requests mitschicken würde
            response = self._session.request(
                method, self._url + path, timeout=self._timeout, allow_redirects=False, **kwargs)
        except requests.RequestException as exc:
            return None, BrevoError(f'{method} {path}', type(exc).__name__)
        if 200 <= response.status_code < 300:
            return response, None
        return response, BrevoError(f'{method} {path}', _reason(response), response.status_code)

    def _rate_limit_wait(self, response):
        try:
            seconds = float(response.headers['x-sib-ratelimit-reset'])
        except (KeyError, ValueError):
            seconds = 1
        return min(max(seconds, 0), self.MAX_RATE_LIMIT_WAIT)


def _reason(response):
    """Statuscode und Brevos `code`; nur wenn er wie ein Code aussieht, denn dort stehen vereinzelt ganze Sätze."""
    try:
        code = response.json().get('code')
    except (ValueError, AttributeError):
        code = None
    valid = isinstance(code, str) and re.fullmatch(r'[a-z_]{1,50}', code)
    return f'{response.status_code} {code}' if valid else str(response.status_code)
