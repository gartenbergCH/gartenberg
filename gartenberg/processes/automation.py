"""Wiederkehrende Aufgaben der Prozesse (openspec: process-automation), registriert in `gartenberg/scheduled.py`.

Ergebnis und Ablauf nennen nur Ids. Der Text eines Fehlers könnte Namen enthalten, er steht deshalb nur in der Logdatei.
"""
import logging
from collections import Counter

from django.db import transaction
from django.utils import timezone

from gartenberg.models import Process
from gartenberg.processes.engine import NotAssessable, reconcile
from gartenberg.processes.registry import process_types

logger = logging.getLogger(__name__)


class ProcessesFailed(Exception):
    """Einzelne Prozesse oder Prozessarten sind gescheitert, alles Übrige ist ausgeführt; der Text nennt beides."""


def update_processes(log):
    """Gleicht die laufenden Prozesse ab und startet danach neue."""
    return _Update(log).run()


def preview_update(log):
    """Führt dasselbe aus und rollt es zurück, statt die Regeln ein zweites Mal zu schreiben."""
    lines = []  # erst danach geschrieben, sonst würde der Ablauf mit zurückgerollt
    try:
        with transaction.atomic():
            result = _Update(lines.append, preview=True).run()
            transaction.set_rollback(True)
        return result
    finally:
        for line in lines:
            log(line)


class _Update:
    """Ein Lauf. Jeder Prozess hat seine eigene Transaktion, ein Fehler betrifft nur ihn."""
    def __init__(self, log, preview=False):
        self.log = log
        self.preview = preview
        self.counts = Counter()
        self.failed = []

    def run(self):
        running = list(Process.objects.filter(status=Process.RUNNING))
        for process in running:
            self._reconcile(process, _describe(process))
        for definition in process_types.values():
            self._start_all(definition)

        result = (
            f'{len(running)} laufende Prozesse geprüft, {self.counts["started"]} gestartet, '
            f'{self.counts["detected"]} mit erkannten Schritten, {self.counts[Process.COMPLETED]} abgeschlossen, '
            f'{self.counts[Process.ABORTED]} abgebrochen, {self.counts["not_assessable"]} nicht beurteilbar.')
        if self.failed:
            raise ProcessesFailed(f'{result} Fehlgeschlagen: {"; ".join(self.failed)}.')
        return result

    def _reconcile(self, process, name):
        try:
            with transaction.atomic():
                changed = reconcile(process)
        except NotAssessable as reason:
            self.counts['not_assessable'] += 1
            self.log(f'{name}: {reason}')
        except Exception as error:
            self._fail(name, error)
        else:
            if changed:
                event = 'detected' if process.status == Process.RUNNING else process.status
                self.counts[event] += 1
                self.log(f'{name}: {"Schritte erkannt" if event == "detected" else process.get_status_display()}')

    def _start_all(self, definition):
        try:
            with transaction.atomic():
                starts = list(definition.candidates())
        except Exception as error:
            self._fail(f'Prozessart «{definition.key}»', error)
            return
        known = set(Process.objects.filter(type=definition.key).values_list('key', flat=True))
        for start in starts:
            if start.key not in known:
                self._start(definition, start)

    def _start(self, definition, start):
        try:
            with transaction.atomic():
                # Ein gleichzeitiger Lauf kann schneller gewesen sein, dann bleibt es bei dessen Prozess
                process, created = Process.objects.get_or_create(type=definition.key, key=start.key, defaults={
                    'subject_id': start.subject_id, 'member': start.member, 'member_name': start.member.get_name(),
                    'data': start.data, 'started_at': timezone.now()})
        except Exception as error:
            self._fail(f'Start von «{definition.key}», Gegenstand {start.subject_id}', error)
            return
        if created:
            # Die Nummer aus einer Vorschau gäbe es danach nicht
            name = _describe(process, 'Neuer Prozess' if self.preview else None)
            self.counts['started'] += 1
            self.log(f'{name}: gestartet')
            # Erst nach dem Start: Scheitert der Abgleich, ist der Prozess trotzdem da und in der Übersicht sichtbar
            self._reconcile(process, name)

    def _fail(self, name, error):
        logger.exception('%s fehlgeschlagen', name)
        self.failed.append(name)
        self.log(f'{name}: fehlgeschlagen ({type(error).__name__})')


def _describe(process, title=None):
    member = f'Mitglied {process.member_id}' if process.member_id else 'ohne Mitglied'
    return f'{title or f"Prozess {process.pk}"} («{process.type}», Gegenstand {process.subject_id}, {member})'
