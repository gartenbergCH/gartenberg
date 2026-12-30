"""Einrichtung der Brevo-Konten: Einstellungen aus der Datenverwaltung, Schlüssel aus der Umgebung."""
from django.conf import settings

from gartenberg.models import BrevoAccount

DISABLED = 'Brevo ist in dieser Umgebung abgeschaltet.'


class SetupError(Exception):
    """Ein Konto ist unvollständig eingerichtet oder passt nicht zu den Listen bei Brevo."""


def is_enabled():
    """In Testumgebungen gibt es ohne ausdrücklich gesetzte Adresse keine (siehe `BREVO_API_URL` in den Settings)."""
    return bool(settings.BREVO_API_URL)


def find_account(name):
    """Einstellungen des Kontos, `None`, wenn es nicht eingerichtet ist.

    Ein inaktives Konto darf noch ohne Schlüssel sein; wer es trotzdem anspricht, ruft `require_key` auf.
    """
    account, key_name = BrevoAccount.objects.filter(account=name).first(), BrevoAccount.key_name(name)
    if account is None and settings.BREVO_API_KEYS[name]:
        raise SetupError(f'{key_name} ist gesetzt, aber das Konto fehlt in der Datenverwaltung')
    if account and account.active:
        require_key(account)
    return account


def require_key(account):
    if not account.api_key:
        raise SetupError(f'Umgebungsvariable {BrevoAccount.key_name(account.account)} fehlt')


def check_lists(expected, available):
    """`expected`: Bezeichnung → Nummer (oder `None`), `available`: Nummer → Name bei Brevo."""
    missing = [f'{label} ({number})' for label, number in expected.items() if number and number not in available]
    if missing:
        existing = ', '.join(f'{number} {name}' for number, name in sorted(available.items())) or 'keine'
        raise SetupError(f'Liste bei Brevo nicht gefunden: {", ".join(missing)}. Vorhanden: {existing}')
