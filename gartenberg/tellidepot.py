"""Abgleich des WhatsApp-Chats mit den Mitgliedern des Depots Aarau Telli (openspec: tellidepot-chat).

Gespeichert ist nur, was im Chat steht (`TellidepotChatEntry`). Der Status entsteht bei jedem Aufruf aus diesem Eintrag
und den Betriebsdaten.
"""
import datetime
import re
from dataclasses import dataclass

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F, Q, TextChoices
from django.utils import timezone
from juntagrico.entity.depot import Depot
from juntagrico.entity.member import Member, SubscriptionMembership
from juntagrico.mailer import EmailBuilder

from gartenberg.jobs.recipients import members_with_permission
from gartenberg.models import TellidepotChatEntry


class TellidepotMissing(Exception):
    def __init__(self):
        super().__init__(f'In der Datenverwaltung gibt es kein Depot mit dem Namen «{settings.TELLIDEPOT_NAME}».')


class OutdatedConfirmation(Exception):
    """Die Bestätigung passt nicht mehr zum aktuellen Status oder zur aktuellen Nummer."""


class Status(TextChoices):
    TO_ADD = 'to-add', 'Einzutragen'
    ADDED = 'added', 'Eingetragen'
    NUMBER_CHANGED = 'number-changed', 'Nummer geändert'
    NO_WHATSAPP = 'no-whatsapp', 'Kein WhatsApp'
    TO_REMOVE = 'to-remove', 'Auszutragen'


class Action(TextChoices):
    ADD = 'add', 'Im Chat eingetragen'
    MARK_NO_WHATSAPP = 'mark-no-whatsapp', 'Kein WhatsApp'
    CHANGE_NUMBER = 'change-number', 'Nummer im Chat geändert'
    RESET = 'reset', 'Zurücksetzen'
    REMOVE = 'remove', 'Aus Chat ausgetragen'


ACTIONS = {
    Status.TO_ADD: [Action.ADD, Action.MARK_NO_WHATSAPP],
    Status.ADDED: [],
    Status.NUMBER_CHANGED: [Action.CHANGE_NUMBER],
    Status.NO_WHATSAPP: [Action.RESET],
    Status.TO_REMOVE: [Action.REMOVE],
}
OPEN_STATUSES = (Status.TO_ADD, Status.NUMBER_CHANGED, Status.TO_REMOVE)


# --- Nummern -----------------------------------------------------------

def normalized_number(number):
    """Nummer ohne Trennzeichen, Schweizer Nummern mit führender 0 statt +41 oder 0041."""
    digits = re.sub(r'[^0-9+]', '', number or '')
    digits = re.sub(r'^\+', '00', digits).replace('+', '')
    # «+41 (0)79 …» enthält die nationale 0 zusätzlich
    return re.sub(r'^00410?', '0', digits)


def same_number(a, b):
    return normalized_number(a) == normalized_number(b)


# --- Übersicht ---------------------------------------------------------

@dataclass(frozen=True)
class Person:
    """Eine Zeile der Übersicht: Mitglied, Chat-Eintrag oder beides."""
    status: Status
    member: Member | None
    entry: TellidepotChatEntry | None
    paused_until: datetime.date | None = None

    @property
    def key(self):
        """Kennung für die Bestätigung; ein gelöschtes Mitglied hat nur noch den Eintrag."""
        return f'member-{self.member.pk}' if self.member else f'entry-{self.entry.pk}'

    @property
    def name(self):
        return self.member.get_name() if self.member else self.entry.name

    @property
    def email(self):
        return self.member.email if self.member else self.entry.email

    @property
    def number(self):
        """Die Nummer, um die es geht: beim Austragen jene im Chat, sonst die aktuelle WhatsApp-Nummer."""
        return self.entry.chat_number if self.status == Status.TO_REMOVE else self.member.get_phone()

    @property
    def chat_number(self):
        return self.entry.chat_number if self.entry else ''

    @property
    def actions(self):
        return ACTIONS[self.status]


@dataclass(frozen=True)
class Overview:
    people: list[Person]  # Zugehörige und Pausierende
    to_remove: list[Person]

    @property
    def member_count(self):
        return sum(person.paused_until is None for person in self.people)

    def with_status(self, status):
        return [person for person in self.people + self.to_remove if person.status == status]


def _member_status(member, entry):
    if entry is None:
        return Status.TO_ADD
    if entry.no_whatsapp:
        return Status.NO_WHATSAPP
    return Status.ADDED if same_number(entry.chat_number, member.get_phone()) else Status.NUMBER_CHANGED


def _current_members(depot, today):
    """Wer heute ein laufendes Abo im Depot bezieht, erster und letzter Tag eingeschlossen.

    juntagricos `joined()` zählt den Austrittstag nicht mehr mit, obwohl er dort «letzter Tag» heisst.
    """
    memberships = SubscriptionMembership.objects.filter(
        Q(leave_date__isnull=True) | Q(leave_date__gte=today),
        Q(subscription__deactivation_date__isnull=True) | Q(subscription__deactivation_date__gte=today),
        join_date__lte=today, subscription__activation_date__lte=today, subscription__depot=depot,
    )
    return list(Member.objects.filter(pk__in=memberships.values('member')))


def _pauses(depot, today):
    """Mitglieder, deren nächste Abo-Mitgliedschaft im Depot erst beginnt, mit dem letzten Tag davor."""
    upcoming = SubscriptionMembership.objects.filter(
        Q(subscription__deactivation_date__isnull=True) | Q(subscription__deactivation_date__gte=F('join_date')),
        join_date__gt=today, subscription__depot=depot,
    ).select_related('member').order_by('join_date')
    pauses = {}
    for membership in upcoming:
        pauses.setdefault(membership.member, membership.join_date - datetime.timedelta(days=1))
    return pauses


def chat_overview(today):
    """Alle Personen des Depots mit ihrem Chatstatus, in konstant vielen Abfragen und ohne etwas zu ändern."""
    depot = Depot.objects.filter(name=settings.TELLIDEPOT_NAME).first()
    if depot is None:
        raise TellidepotMissing
    entries = list(TellidepotChatEntry.objects.select_related('member'))
    by_member = {entry.member_id: entry for entry in entries if entry.member_id}

    members = _current_members(depot, today)
    people = [Person(_member_status(member, entry := by_member.get(member.pk)), member, entry) for member in members]
    present = {member.pk for member in members}
    for member, paused_until in _pauses(depot, today).items():
        entry = by_member.get(member.pk)
        if entry and member.pk not in present:
            present.add(member.pk)
            people.append(Person(_member_status(member, entry), member, entry, paused_until))

    to_remove = [Person(Status.TO_REMOVE, entry.member, entry) for entry in entries
                 if entry.member_id not in present and not entry.no_whatsapp]
    return Overview(
        sorted(people, key=lambda p: (p.member.last_name.lower(), p.member.first_name.lower(), p.member.pk)),
        sorted(to_remove, key=lambda p: (p.name.lower(), p.entry.pk)),
    )


# --- Bestätigen --------------------------------------------------------

def confirm(action, person, number, today):
    """Hält fest, was im Chat erledigt wurde, und gibt die Person (Stand vorher) zurück.

    `person` ist `Person.key`, `number` die angezeigte Nummer. Passt beides nicht mehr zum aktuellen Stand, ändert sich
    nichts, und es folgt `OutdatedConfirmation`.
    """
    try:
        with transaction.atomic():
            # Bestätigungen nacheinander abarbeiten; die Sperre braucht feste Reihenfolge
            list(TellidepotChatEntry.objects.select_for_update().order_by('pk'))
            overview = chat_overview(today)
            row = next((p for p in overview.people + overview.to_remove if p.key == person), None)
            if row is None or action not in row.actions or not same_number(number, row.number):
                raise OutdatedConfirmation
            _apply(Action(action), row)
            return row
    except IntegrityError as error:
        # Zwei erste Bestätigungen derselben Person zugleich: Es gab noch keinen Eintrag zum Sperren
        raise OutdatedConfirmation from error


def _apply(action, row):
    if action in (Action.RESET, Action.REMOVE):
        row.entry.delete()
        return
    entry = row.entry or TellidepotChatEntry(member=row.member)
    entry.name, entry.email = row.name, row.email
    entry.no_whatsapp = action == Action.MARK_NO_WHATSAPP
    entry.chat_number = '' if entry.no_whatsapp else row.number
    entry.confirmed_at = timezone.now()
    entry.save()


# --- Tägliche Meldung --------------------------------------------------

def report_open_changes(log):
    """Mailt die offenen Mutationen allen, denen «Tellidepot verwalten» zugewiesen ist."""
    # Vor der Prüfung des Depots, damit die Angaben auch verschwinden, wenn es fehlt
    TellidepotChatEntry.objects.filter(member__isnull=True, no_whatsapp=True).delete()

    overview = chat_overview(timezone.localdate())
    changes = [(status, people) for status in OPEN_STATUSES if (people := overview.with_status(status))]
    if not changes:
        return 'Keine offenen Mutationen.'
    counts = ', '.join(f'{len(people)} {status.label}' for status, people in changes)
    for status, people in changes:
        for person in people:
            log(f'{status.label}: ' + (
                f'Mitglied {person.member.pk}' if person.member else f'Chat-Eintrag {person.entry.pk} (Mitglied gelöscht)'))

    recipients = members_with_permission('manage_tellidepot')
    if not recipients:
        log('Keine Mail versendet: Empfänger fehlen.')
        return f'{counts}. Keine Mail versendet: Die Berechtigung «Tellidepot verwalten» ist niemandem zugewiesen.'
    EmailBuilder(
        recipients, 'Tellidepot-Chat: offene Mutationen', 'gartenberg/mails/tellidepot_changes.txt', {'changes': changes},
    ).send()
    log(f'Mail an Mitglied {", ".join(str(member.pk) for member in recipients)}')
    return f'{counts}. Mail an {len(recipients)} Empfänger.'
