"""Bausteine, aus denen eine Prozessart besteht, samt Prüfung beim Registrieren.

Alle Funktionen einer Definition erhalten den `Context` und sind reine Abfragen: Sie laufen bei jedem Öffnen der Seiten
und dürfen nichts schreiben.
"""
import datetime
import re
from abc import ABC, abstractmethod
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, NamedTuple

from django.utils import timezone
from juntagrico.entity.member import Member


class Context:
    """Stand eines Prozesses, nach dem seine Definition urteilt."""
    def __init__(self, process, definition, subject):
        self.process = process
        self.definition = definition
        self.subject = subject
        self.today = timezone.localdate()
        self._records = {record.key: record for record in process.steps.all()}
        self._mails = defaultdict(list)
        for mail in process.mails.all():
            self._mails[mail.step_key].append(mail)

    def record(self, step_key):
        """Was zum Schritt festgehalten ist (`ProcessStep`), sonst `None`."""
        return self._records.get(step_key)

    def data(self, step_key):
        """Angaben zum Schritt, auch wenn er noch nicht erledigt ist."""
        record = self.record(step_key)
        return record.data if record else {}

    def outcome(self, step_key):
        """Schlüssel des gewählten Ausgangs, sonst leer."""
        record = self.record(step_key)
        return record.outcome if record else ''

    def mails(self, step_key):
        """Aus dem Schritt versendete Mails (`ProcessMail`), die älteste zuerst."""
        return self._mails.get(step_key, [])


@dataclass(frozen=True)
class Start:
    """Anlass für einen Prozess. Solange einer mit demselben `key` aufbewahrt wird, startet kein weiterer."""
    key: str
    subject_id: int
    member: Member
    data: dict = field(default_factory=dict)


class Info(NamedTuple):
    label: str
    value: str
    link: str = ''


class Outcome(NamedTuple):
    key: str
    label: str
    note_required: bool = False


@dataclass(frozen=True)
class Condition:
    """Wann ein Schritt gilt. Beurteilt wird sie erst, wenn seine Voraussetzungen erledigt sind."""
    label: str  # bei `outcome_is` leer, dort gilt die Bezeichnung des Ausgangs
    test: Callable[[Context], bool]
    outcome: tuple[str, str] | None = None  # Schritt und Ausgang, nur bei `outcome_is`


def outcome_is(step_key, outcome_key):
    """Der Schritt gilt nur, wenn ein früherer so ausging."""
    return Condition('', lambda context: context.outcome(step_key) == outcome_key, (step_key, outcome_key))


class StepMail(NamedTuple):
    key: str
    label: str
    completes: bool = True  # erledigt den Schritt


class Link(NamedTuple):
    """Wert einer Variable, der in der Mail als Link erscheint."""
    label: str
    address: str  # vollständig, mit https://


class Variable(NamedTuple):
    """Variable für die Mails einer Prozessart. Ohne Wert (`None` oder leer) lässt sich die Mail so nicht versenden."""
    description: str  # Erklärung an der Vorlage
    value: Callable[[Context], str | Link | None]


# In jeder Mail verfügbar, die Werte setzt `gartenberg.processes.mails` ein
COMMON_VARIABLES = {
    'Vorname': 'Vorname des Mitglieds',
    'Nachname': 'Nachname des Mitglieds',
    'Absender': 'Name der Person, welche die Mail versendet',
}


def no_due(context):
    """Für `Step.due`: Der Schritt wird nie fällig."""
    return None


@dataclass(frozen=True)
class Step:
    key: str
    label: str
    description: str = ''
    after: tuple[str, ...] = ()  # Voraussetzungen; sie stehen in `ProcessDefinition.steps` weiter oben
    condition: Condition | None = None
    # Fälligkeit, auch für wartende Schritte abgefragt; `None` als Ergebnis: (noch) keine. Ohne Regel 7 Tage nach Freigabe
    due: Callable[[Context], datetime.date | None] | None = None
    detect: Callable[[Context], bool] | None = None  # ist er gemäss Betriebsdaten erledigt?
    manual: bool = True  # von Hand erledigbar; bei `False` nur mit einem der `outcomes`
    outcomes: tuple[Outcome, ...] = ()
    form: type | None = None  # Unterklasse von `gartenberg.processes.forms.StepForm`
    obstacle: Callable[[Context], str | None] | None = None  # was der Erledigung im Weg steht
    mail: StepMail | None = None
    info: Callable[[Context], list[Info]] | None = None
    links: Callable[[Context], list[tuple[str, str]]] | None = None  # Bezeichnung und Adresse

    @property
    def completable_by_hand(self):
        return self.manual or bool(self.outcomes)

    def outcome_label(self, key):
        return next((outcome.label for outcome in self.outcomes if outcome.key == key), key)


class ProcessDefinition(ABC):
    """Eine Prozessart. Beim Ändern gilt der neue Ablauf sofort auch für laufende Prozesse."""
    key: str
    label: str
    steps: tuple[Step, ...]
    variables: Mapping[str, Variable] = {}  # zusätzliche Variablen für die Mails, nach Name

    @abstractmethod
    def candidates(self) -> Iterable[Start]:
        """Alle Anlässe, zu denen es einen Prozess geben soll, auch jene mit bestehendem Prozess."""

    @abstractmethod
    def subjects(self, ids) -> Mapping[int, Any]:
        """Worum es geht, etwa die Abos, nach `Process.subject_id`; nicht mehr vorhandene fehlen.

        Die Übersicht lädt damit alle auf einmal. Was die Schritte abfragen, deshalb mit `select_related` mitladen.
        """

    def obsolete(self, context) -> str | None:
        """Grund, falls der Anlass weggefallen ist."""
        return None

    def info(self, context) -> list[Info]:
        return []

    def step(self, key):
        return next((step for step in self.steps if step.key == key), None)

    def condition_label(self, step):
        """Wann der Schritt gilt, leer ohne Bedingung."""
        if step.condition and step.condition.outcome:
            key, outcome = step.condition.outcome
            return self.step(key).outcome_label(outcome)
        return step.condition.label if step.condition else ''

    def check(self):
        """Löst bei einem Fehler in der Definition `ValueError` aus."""
        _check_key(self.key, f'Prozessart «{self.key}»')
        preceding = {}  # Schritt -> direkte und indirekte Voraussetzungen
        for step in self.steps:
            where = f'Prozessart «{self.key}», Schritt «{step.key}»'
            _check_key(step.key, where)
            if step.key in preceding:
                raise ValueError(f'{where}: Der Schritt ist doppelt definiert.')
            preceding[step.key] = self._check_prerequisites(step, preceding, where)
            self._check_completion(step, where)
        self._check_mails()
        self._check_variables()

    def _check_prerequisites(self, step, preceding, where):
        """Gibt alle direkten und indirekten Voraussetzungen zurück."""
        found = set()
        for key in step.after:
            if self.step(key) is None:
                raise ValueError(f'{where}: Die Voraussetzung «{key}» gibt es nicht.')
            if key not in preceding:
                raise ValueError(f'{where}: Die Voraussetzung «{key}» muss vor dem Schritt stehen.')
            found |= {key} | preceding[key]
        if step.condition and step.condition.outcome:
            key, outcome = step.condition.outcome
            # Sonst gälte der Schritt als nicht zutreffend, solange der Entscheid noch aussteht
            if key not in found:
                raise ValueError(f'{where}: Die Bedingung verweist auf «{key}», das keine Voraussetzung ist.')
            if outcome not in [known.key for known in self.step(key).outcomes]:
                raise ValueError(f'{where}: Den Ausgang «{outcome}» gibt es bei «{key}» nicht.')
        return found

    @staticmethod
    def _check_completion(step, where):
        if not (step.completable_by_hand or step.detect or step.mail and step.mail.completes):
            raise ValueError(f'{where}: Der Schritt lässt sich nicht erledigen.')
        reserved = {'note', 'outcome'} & set(step.form.base_fields if step.form else ())
        if reserved:
            raise ValueError(f'{where}: Den Feldnamen «{reserved.pop()}» verwendet die Seite selbst.')

    def _check_mails(self):
        """Zu jeder Mail gehört eine eigene Vorlage, die an Schlüssel und Bezeichnung hängt."""
        keys = set()
        for step in self.steps:
            if step.mail is None:
                continue
            where = f'Prozessart «{self.key}», Schritt «{step.key}»'
            if not isinstance(step.mail, StepMail) or not step.mail.label:
                raise ValueError(f'{where}: Die Mail «{getattr(step.mail, "key", step.mail)}» ist nicht definiert.')
            _check_key(step.mail.key, where)
            if step.mail.key in keys:
                raise ValueError(f'{where}: Die Mail «{step.mail.key}» ist doppelt definiert.')
            keys.add(step.mail.key)

    def _check_variables(self):
        names = {name.casefold() for name in COMMON_VARIABLES}
        for name in self.variables:
            where = f'Prozessart «{self.key}», Variable «{name}»'
            if not re.fullmatch(r'\w+([ -]\w+)*', name):
                raise ValueError(f'{where}: Der Name darf nur Buchstaben, Ziffern, einzelne Leerzeichen, _ und - enthalten.')
            if name.casefold() in names:
                raise ValueError(f'{where}: Den Namen gibt es bereits; Gross- und Kleinschreibung spielt keine Rolle.')
            names.add(name.casefold())


def _check_key(key, where):
    """Schlüssel stehen in Adressen und in Spalten mit 50 Zeichen."""
    if not re.fullmatch(r'[a-z0-9_-]{1,50}', key):
        raise ValueError(f'{where}: Der Schlüssel «{key}» darf nur a–z, 0–9, _ und - enthalten, höchstens 50 Zeichen.')
