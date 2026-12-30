"""Verzeichnis der wiederkehrenden Aufgaben.

Registriert wird in `gartenberg/scheduled.py`, das `GartenbergConfig.ready()` lädt.
"""
import datetime
from collections.abc import Callable
from dataclasses import dataclass

from django.utils import timezone


Log = Callable[[str], None]


# Vorgesehener Tag der Periode, in der ein Kalendertag liegt

def _same_day(day):
    return day


def _monday(day):
    return day - datetime.timedelta(days=day.weekday())


def _first_of_month(day):
    return day.replace(day=1)


@dataclass(frozen=True)
class Job:
    name: str
    label: str
    hour: int
    run: Callable[[Log], str]
    scheduled_day: Callable[[datetime.date], datetime.date]
    preview: Callable[[Log], str] | None = None

    @property
    def has_preview(self):
        """Für Templates: Sie riefen `preview` auf, statt nur nachzusehen."""
        return self.preview is not None

    def due_date(self, now):
        """Tag, für den die Aufgabe zum Zeitpunkt `now` fällig ist, vor dessen Startstunde `None`.

        Er bleibt bis zum Ende der Periode derselbe: Fällt das Auslösen aus, wird die Aufgabe nachgeholt, und die Sperre
        über (`job`, `due_date`) gilt für die ganze Periode.
        """
        local = timezone.localtime(now)
        day = self.scheduled_day(local.date())
        return day if day < local.date() or local.hour >= self.hour else None


jobs: dict[str, Job] = {}


def daily_job(name, label, hour, preview=None):
    """Registriert eine Funktion als tägliche Aufgabe, fällig ab der Stunde `hour` in Schweizer Zeit.

    Die Funktion erhält `log`, das eine Zeile im Ablauf des Laufs festhält, gibt das Ergebnis fürs Protokoll zurück und
    meldet Fehler als Ausnahme. Alle drei Texte enthalten keine Personendaten, Personen werden mit ihrer Id genannt.
    `preview` hat dieselbe Signatur und zeigt freiwillig, was ein Lauf ändern würde, ohne etwas zu ändern.
    """
    return _register(name, label, hour, _same_day, preview)


def weekly_job(name, label, hour, preview=None):
    """Wie `daily_job`, fällig einmal pro Kalenderwoche, ab Montag zur Stunde `hour`."""
    return _register(name, label, hour, _monday, preview)


def monthly_job(name, label, hour, preview=None):
    """Wie `daily_job`, fällig einmal pro Kalendermonat, ab dem Ersten zur Stunde `hour`."""
    return _register(name, label, hour, _first_of_month, preview)


def _register(name, label, hour, scheduled_day, preview):
    datetime.time(hour)  # weist eine Stunde ab, die es nicht gibt; die Aufgabe liefe sonst still nie

    def register(func):
        if name in jobs:
            raise ValueError(f'Die Aufgabe «{name}» ist bereits registriert.')
        jobs[name] = Job(name, label, hour, func, scheduled_day, preview)
        return func
    return register
