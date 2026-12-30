"""Verzeichnis der wiederkehrenden Aufgaben.

Registriert wird in `gartenberg/scheduled.py`, das `GartenbergConfig.ready()` lädt.
"""
import datetime
from collections.abc import Callable
from dataclasses import dataclass

from django.utils import timezone


Log = Callable[[str], None]


@dataclass(frozen=True)
class Job:
    name: str
    label: str
    hour: int
    run: Callable[[Log], str]
    preview: Callable[[Log], str] | None = None

    @property
    def has_preview(self):
        """Für Templates: Sie riefen `preview` auf, statt nur nachzusehen."""
        return self.preview is not None

    def due_date(self, now):
        """Tag, für den die Aufgabe zum Zeitpunkt `now` fällig ist, vor der Startstunde `None`."""
        local = timezone.localtime(now)
        return local.date() if local.hour >= self.hour else None


jobs: dict[str, Job] = {}


def daily_job(name, label, hour, preview=None):
    """Registriert eine Funktion als tägliche Aufgabe, fällig ab der Stunde `hour` in Schweizer Zeit.

    Die Funktion erhält `log`, das eine Zeile im Ablauf des Laufs festhält, gibt das Ergebnis fürs Protokoll zurück und
    meldet Fehler als Ausnahme. Alle drei Texte enthalten keine Personendaten, Personen werden mit ihrer Id genannt.
    `preview` hat dieselbe Signatur und zeigt freiwillig, was ein Lauf ändern würde, ohne etwas zu ändern.
    """
    datetime.time(hour)  # weist eine Stunde ab, die es nicht gibt; die Aufgabe liefe sonst still nie

    def register(func):
        if name in jobs:
            raise ValueError(f'Die Aufgabe «{name}» ist bereits registriert.')
        jobs[name] = Job(name, label, hour, func, preview)
        return func
    return register
