"""Täglicher Abgleich der Verteilerlisten bei Brevo mit den Betriebsdaten.

Je Konto wird zuerst alles gelesen und daraus der ganze Plan erstellt, erst dann wird geändert. Der Plan entsteht je Person
statt je Liste: Ein Listenwechsel ist damit eine einzige Änderung am selben Kontakt, dessen Verlauf und Blockierung bleiben.
"""
import logging
from collections import Counter
from dataclasses import dataclass, replace

from django.db.models import TextChoices
from django.utils import timezone
from juntagrico.mailer import EmailBuilder

from gartenberg.brevo.accounts import DISABLED, SetupError, check_lists, find_account, is_enabled, require_key
from gartenberg.brevo.client import FIRST_NAME, LAST_NAME, BrevoClient, BrevoError
from gartenberg.brevo.targets import Role, load_people
from gartenberg.jobs.recipients import members_with_permission
from gartenberg.models import BrevoAccount, BrevoProtectedAddress

logger = logging.getLogger(__name__)

MAX_REASONS = 5  # im Ergebnis; der Ablauf nennt alle


class SyncFailed(Exception):
    """Mindestens ein Konto ist nicht vollständig abgeglichen; der Text nennt Anzahlen und Gründe aller Konten."""


# --- Plan --------------------------------------------------------------

class Kind(TextChoices):
    CREATE = 'create', 'neu'
    UPDATE = 'update', 'geändert'
    REMOVE = 'remove', 'entfernt'
    DELETE = 'delete', 'gelöscht'


@dataclass(frozen=True)
class Change:
    """Genau eine Anfrage an Brevo."""
    kind: Kind
    email: str
    first_name: str
    last_name: str
    description: str  # ohne Personendaten
    member_id: int | None = None
    contact_id: int | None = None
    former_name: str = ''
    attributes: dict | None = None
    add: frozenset[int] = frozenset()
    remove: frozenset[int] = frozenset()

    @property
    def who(self):
        return _who(self.member_id, self.contact_id)

    @property
    def log_line(self):
        return f'{self.who}: {self.description}'


@dataclass(frozen=True)
class Plan:
    changes: list[Change]
    protected: list[str]  # Ids der Kontakte, die nur wegen des Schutzes nicht gelöscht werden


def plan(lists, contacts, people, protected=frozenset(), delete_unlisted=False):
    """Alle Änderungen, die Brevo auf den Stand der Betriebsdaten bringen, ohne Seiteneffekte.

    `lists`: Rolle → Nummer der Liste, nur hinterlegte; `people`: siehe `load_people`; `protected`: Adressen.
    """
    contacts = {contact.email: contact for contact in contacts if contact.has_address}
    changes = [
        Change(Kind.CREATE, person.email, person.first_name, person.last_name, f'neu angelegt in {person.role.label}',
               member_id=person.member_id, add=frozenset([lists[person.role]]))
        for person in people.values() if person.role in lists and person.email not in contacts
    ]
    kept = []
    for contact in contacts.values():
        person = people.get(contact.email)
        if person and person.role in lists:
            change = _update(contact, person, lists)
        else:
            change, is_kept = _leave(contact, person, lists, contact.email in protected, delete_unlisted)
            if is_kept:
                kept.append(_who(person and person.member_id, contact.id))
        if change:
            changes.append(change)
    return Plan(changes, kept)


def _update(contact, person, lists):
    target = lists[person.role]
    add = frozenset([target]) - contact.list_ids
    remove = (contact.list_ids & frozenset(lists.values())) - {target}
    renamed = (contact.first_name, contact.last_name) != (person.first_name, person.last_name)
    parts = []
    if add:
        parts.append(f'in {person.role.label} aufgenommen')
    if remove:
        parts.append(_removed_from(remove, lists))
    if renamed:
        parts.append('Name angepasst')
    if not parts:
        return None
    return Change(
        Kind.UPDATE, person.email, person.first_name, person.last_name, ', '.join(parts), person.member_id, contact.id,
        former_name=f'{contact.first_name} {contact.last_name}'.strip() or 'ohne Name' if renamed else '',
        attributes={FIRST_NAME: person.first_name, LAST_NAME: person.last_name} if renamed else None,
        add=add, remove=remove)


def _leave(contact, person, lists, is_protected, delete_unlisted):
    """Änderung an einem Kontakt, der auf keine Liste gehört, und ob ihn nur der Schutz vor dem Löschen bewahrt."""
    remove = contact.list_ids & frozenset(lists.values())
    loses_last_list = bool(remove) and remove == contact.list_ids
    delete = loses_last_list or (not contact.list_ids and delete_unlisted)
    change = Change(Kind.REMOVE, contact.email, contact.first_name, contact.last_name, _removed_from(remove, lists),
                    person and person.member_id, contact.id, remove=remove)
    if delete and not is_protected:
        # Direkt, ohne vorher aus der Liste zu entfernen: Nach einem Abbruch findet ihn der nächste Lauf dort noch
        origin = f', bisher in {_labels(remove, lists)}' if remove else ', stand auf keiner Liste'
        return replace(change, kind=Kind.DELETE, description=f'gelöscht{origin}', remove=frozenset()), False
    return change if remove else None, delete


def _labels(numbers, lists):
    return ', '.join(role.label for role, number in lists.items() if number in numbers)


def _removed_from(numbers, lists):
    return f'aus {_labels(numbers, lists)} entfernt'


def _who(member_id, contact_id):
    return ', '.join(f'{label} {pk}' for label, pk in (('Mitglied', member_id), ('Brevo', contact_id)) if pk)


# --- Konto -------------------------------------------------------------

@dataclass
class Outcome:
    """Was in einem Konto geschah, für Ergebnis und Bericht."""
    name: str
    done: list[Change]
    protected: int = 0
    failures: list[str] = None
    summary: str = ''  # ersetzt die Anzahlen, wenn das Konto gar nicht bearbeitet wurde

    def __post_init__(self):
        self.failures = self.failures or []

    @property
    def counts(self):
        kinds = Counter(change.kind for change in self.done)
        return ', '.join([f'{kinds[kind]} {kind.label}' for kind in Kind] + [f'{self.protected} geschützt'])

    @property
    def groups(self):
        """Ausgeführte Änderungen nach Art, für den Bericht."""
        groups = ((kind.label.capitalize(), [change for change in self.done if change.kind == kind]) for kind in Kind)
        return [(label, changes) for label, changes in groups if changes]


def _role_lists(account):
    numbers = {
        Role.MAIN: account.main_list, Role.CO: account.co_list, Role.NO_SUBSCRIPTION: account.no_subscription_list,
        Role.INTERESTED: account.interested_list,
    }
    return {role: number for role, number in numbers.items() if number}


def _read_plan(account, client, people, protected):
    """Liest das ganze Konto und plant; jede Unstimmigkeit ist ein Fehler, bevor etwas geändert wurde."""
    if not any(person.role == Role.MAIN for person in people.values()):
        raise SetupError('In den Betriebsdaten gibt es keinen einzigen Hauptbezüger')
    lists = _role_lists(account)
    check_lists({**{role.label: number for role, number in lists.items()},
                 'Interessierte (manuell)': account.interested_manual_list}, client.lists())
    return plan(lists, client.contacts(), people, protected, account.delete_unlisted)


def _execute(change, client):
    """Führt die Änderung aus und gibt die Zeile für den Ablauf zurück."""
    if change.kind == Kind.CREATE:
        list_id, = change.add
        contact_id = client.create(change.email, change.first_name, change.last_name, list_id)
        return change.log_line + (f' (Brevo {contact_id})' if contact_id else '')
    if change.kind == Kind.DELETE:
        client.delete(change.contact_id)
    else:
        client.update(change.contact_id, change.attributes, change.add, change.remove)
    return change.log_line


def _sync_account(account, client, people, protected, outcome, log):
    todo = _read_plan(account, client, people, protected)
    outcome.protected = len(todo.protected)
    for who in todo.protected:
        log(f'{who}: geschützt, nicht gelöscht')
    for index, change in enumerate(todo.changes):
        try:
            line = _execute(change, client)
        except BrevoError as error:
            log(f'{change.log_line} – fehlgeschlagen ({error})')
            if not error.concerns_contact:
                log(f'Abgebrochen, {len(todo.changes) - index} Änderungen nicht ausgeführt')
                raise
            outcome.failures.append(str(error))
        else:
            outcome.done.append(change)
            log(line)


def _preview_account(account, client, people, protected, outcome, log):
    todo = _read_plan(account, client, people, protected)
    for who in todo.protected:
        log(f'{who}: geschützt, nicht gelöscht')
    for change in todo.changes:
        log(change.log_line)
    outcome.done, outcome.protected = todo.changes, len(todo.protected)


# --- Aufgabe -----------------------------------------------------------

def _process_accounts(process, log, include_inactive=False):
    """Bearbeitet jedes eingerichtete Konto für sich: Ein Fehler im einen hält das andere nicht auf."""
    people = load_people(timezone.localdate())
    protected = frozenset(BrevoProtectedAddress.objects.values_list('address', flat=True))
    outcomes = []
    for name, label in BrevoAccount.ACCOUNT_CHOICES:
        outcome = Outcome(label, [])
        try:
            account = find_account(name)
            if account is None:
                continue
            outcomes.append(outcome)
            if not account.active and not include_inactive:
                outcome.summary = 'inaktiv'
                continue
            require_key(account)
            process(account, BrevoClient(account.api_key), people, protected, outcome,
                    lambda line, label=label: log(f'{label}: {line}'))
        except (SetupError, BrevoError) as error:
            _fail(outcomes, outcome, str(error))
        except Exception as error:
            # Der Text einer unerwarteten Ausnahme könnte Personendaten enthalten
            logger.exception('Kontaktsync: Konto %s unerwartet abgebrochen', label)
            _fail(outcomes, outcome, f'unerwarteter Fehler {type(error).__name__}')
    return outcomes


def _fail(outcomes, outcome, reason):
    outcome.failures.append(reason)
    if outcome not in outcomes:
        outcomes.append(outcome)


def _finish(outcomes, describe, notes=(), failed=False):
    """Ergebnis über alle Konten; als Ausnahme, wenn etwas fehlschlug."""
    if not outcomes:
        return 'Kein Konto eingerichtet.'
    parts = []
    for outcome in outcomes:
        text = f'{outcome.name}: {outcome.summary or describe(outcome)}'
        if outcome.failures:
            reasons = list(dict.fromkeys(outcome.failures))
            more = f' und {len(reasons) - MAX_REASONS} weitere' if len(reasons) > MAX_REASONS else ''
            text += f', {len(outcome.failures)} Fehler: {"; ".join(reasons[:MAX_REASONS])}{more}'
        parts.append(f'{text}.')
    result = ' '.join([*parts, *notes])
    if failed or any(outcome.failures for outcome in outcomes):
        raise SyncFailed(result)
    return result


def sync_contacts(log):
    """Gleicht alle aktiven Konten ab und mailt einen Bericht über das Ausgeführte."""
    if not is_enabled():
        return DISABLED
    outcomes = _process_accounts(_sync_account, log)
    notes, failed = [], False
    if any(outcome.done for outcome in outcomes):
        try:
            notes.append(_send_report(outcomes, log))
        except Exception as error:
            logger.exception('Bericht des Kontaktsyncs konnte nicht versendet werden')
            notes.append(f'Bericht nicht versendet ({type(error).__name__}).')
            failed = True
    return _finish(outcomes, lambda outcome: outcome.counts, notes, failed)


def preview_contacts(log):
    """Zeigt für alle erfassten Konten, auch inaktive, was ein Lauf ändern würde."""
    if not is_enabled():
        return DISABLED
    outcomes = _process_accounts(_preview_account, log, include_inactive=True)
    return _finish(outcomes, lambda outcome: f'{len(outcome.done)} Änderungen ({outcome.counts})')


def _send_report(outcomes, log):
    recipients = members_with_permission('view_contact_sync')
    if not recipients:
        log('Kein Bericht versendet: Empfänger fehlen.')
        return ('Kein Bericht versendet: Die Berechtigung «Kontaktsync ansehen und Meldungen erhalten» ist niemandem '
                'zugewiesen.')
    EmailBuilder(
        recipients, 'Kontaktsync: Änderungen bei Brevo', 'gartenberg/mails/contact_sync_report.txt',
        {'outcomes': [outcome for outcome in outcomes if outcome.done]},
    ).send()
    log(f'Bericht an {len(recipients)} Empfänger')
    return f'Bericht an {len(recipients)} Empfänger.'
