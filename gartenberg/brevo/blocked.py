"""Blockierte Kontakte des Kontos GartenBerg: Übersicht für die Seite «Kontaktsync» und tägliche Meldung."""
import logging
from dataclasses import dataclass

from juntagrico.entity.member import Member
from juntagrico.mailer import EmailBuilder

from gartenberg.brevo.accounts import DISABLED, SetupError, check_lists, find_account, is_enabled, require_key
from gartenberg.brevo.client import BrevoClient, BrevoError, Contact
from gartenberg.jobs.recipients import members_with_permission
from gartenberg.models import BrevoAccount

logger = logging.getLogger(__name__)

ACCOUNT = BrevoAccount.GARTENBERG
PAGE_TIMEOUT = 10


class ReportFailed(Exception):
    """Die Meldung ging nicht hinaus; der Text enthält keine Personendaten."""


@dataclass(frozen=True)
class BlockedContact:
    contact: Contact
    list_names: list[str]


def _blocked_contacts(client, lists):
    """Alle blockierten Kontakte, auch ohne Liste, nach Nachname."""
    contacts = sorted((contact for contact in client.contacts() if contact.blocked),
                      key=lambda contact: (contact.last_name.lower(), contact.first_name.lower(), contact.id))
    return [BlockedContact(contact, [lists.get(number, f'Liste {number}') for number in sorted(contact.list_ids)])
            for contact in contacts]


def load_overview():
    """Blockierte Kontakte auf mindestens einer Liste für die Seite, ohne Warten und Wiederholen.

    `SetupError`, wenn das Konto nicht eingerichtet ist, `BrevoError`, wenn Brevo nicht richtig antwortet.
    """
    account = find_account(ACCOUNT)
    if account is None:
        raise SetupError('Das Konto fehlt')
    require_key(account)
    client = BrevoClient(account.api_key, timeout=PAGE_TIMEOUT, patient=False)
    return [entry for entry in _blocked_contacts(client, client.lists()) if entry.contact.list_ids]


def report_blocked_contacts(log):
    """Mailt die meldepflichtigen blockierten Kontakte, täglich, solange die Blockierung besteht."""
    if not is_enabled():
        return DISABLED
    label = dict(BrevoAccount.ACCOUNT_CHOICES)[ACCOUNT]
    try:
        account = find_account(ACCOUNT)
        if account is None:
            return f'Das Konto {label} ist nicht eingerichtet.'
        if not account.active:
            return f'Das Konto {label} ist inaktiv.'
        entries = _reportable(account)
    except (SetupError, BrevoError) as error:
        raise ReportFailed(f'{label}: {error}') from error
    if not entries:
        return 'Keine meldepflichtigen blockierten Kontakte.'

    member_ids = dict(Member.objects.values_list('email', 'pk'))
    for entry in entries:
        member_id = member_ids.get(entry.contact.email)
        log((f'Mitglied {member_id}, ' if member_id else '') + f'Brevo {entry.contact.id}: blockiert')
    return f'{len(entries)} blockierte Kontakte. {_send(entries, log)}'


def _reportable(account):
    """Alle ausser jenen, die ausschliesslich auf Ausnahmelisten stehen; wer auf keiner Liste steht, zählt dazu."""
    exempt = {'Nebenbezüger': account.co_list, 'Interessierte': account.interested_list,
              'Interessierte (manuell)': account.interested_manual_list}
    client = BrevoClient(account.api_key)
    lists = client.lists()
    check_lists(exempt, lists)
    numbers = set(exempt.values())
    return [entry for entry in _blocked_contacts(client, lists)
            if not entry.contact.list_ids or not entry.contact.list_ids <= numbers]


def _send(entries, log):
    recipients = members_with_permission('view_contact_sync')
    if not recipients:
        log('Keine Mail versendet: Empfänger fehlen.')
        return ('Keine Mail versendet: Die Berechtigung «Kontaktsync ansehen und Meldungen erhalten» ist niemandem '
                'zugewiesen.')
    try:
        EmailBuilder(
            recipients, 'Kontaktsync: blockierte Kontakte bei Brevo', 'gartenberg/mails/blocked_contacts.txt',
            {'entries': entries},
        ).send()
    except Exception as error:
        # Der Text eines Mailfehlers nennt vereinzelt die Adressen der Empfänger
        raise ReportFailed(
            f'{len(entries)} blockierte Kontakte. Meldung nicht versendet ({type(error).__name__}).') from error
    log(f'Mail an {len(recipients)} Empfänger')
    return f'Mail an {len(recipients)} Empfänger.'
