"""Wiederkehrende Aufgaben der Prozesse (openspec: process-automation), registriert in `gartenberg/scheduled.py`.

Ergebnis und Ablauf nennen nur Ids. Der Text eines Fehlers könnte Namen enthalten, er steht deshalb nur in der Logdatei.
"""
import logging
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from juntagrico.mailer import EmailBuilder

from gartenberg.jobs.recipients import MailNotSent, members_with_permission, nobody_assigned
from gartenberg.models import Process
from gartenberg.processes.access import managers
from gartenberg.processes.engine import NotAssessable, StepState, build_context, delete, evaluate, reconcile
from gartenberg.processes.registry import process_types, type_label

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


def report_processes(log):
    """Mailt den Zuständigen, was neu, fällig oder hinfällig ist, und löscht danach abgelaufene Prozesse."""
    return _Report(log).run()


def preview_report(log):
    """Zählt nur: Eine versendete Mail liesse sich nicht zurückrollen."""
    return _Report(log, preview=True).run()


class _Run:
    """Ein Lauf. Jeder Prozess hat seine eigene Transaktion, ein Fehler betrifft nur ihn."""
    def __init__(self, log, preview=False):
        self.log = log
        self.preview = preview
        self.counts = Counter()
        self.failed = []

    def _finish(self, result):
        if self.failed:
            raise ProcessesFailed(f'{result} Fehlgeschlagen: {"; ".join(self.failed)}.')
        return result

    def _fail(self, name, error):
        logger.exception('%s fehlgeschlagen', name)
        self.failed.append(name)
        self.log(f'{name}: fehlgeschlagen ({type(error).__name__})')


class _Update(_Run):
    """Abgleichen und starten."""
    def run(self):
        running = list(Process.objects.filter(status=Process.RUNNING))
        for process in running:
            self._reconcile(process, _describe(process))
        for definition in process_types.values():
            self._start_all(definition)

        return self._finish(
            f'{len(running)} laufende Prozesse geprüft, {self.counts["started"]} gestartet, '
            f'{self.counts["detected"]} mit erkannten Schritten, {self.counts[Process.COMPLETED]} abgeschlossen, '
            f'{self.counts[Process.ABORTED]} abgebrochen, {self.counts["not_assessable"]} nicht beurteilbar.')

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


@dataclass
class _Entry:
    """Was zu einem Prozess zu melden ist."""
    process: Process
    label: str
    started: bool
    aborted: bool
    due: list[StepState] = field(default_factory=list)


class _Report(_Run):
    """Melden und löschen."""
    def run(self):
        for member, entries in self._by_recipient(self._entries()).items():
            self._send(member, entries)
        self._delete_expired()
        counts = self.counts
        return self._finish(
            f'{counts["started"]} neue Prozesse, {counts["due"]} fällige Schritte, {counts["aborted"]} Abbrüche; '
            f'{counts["mails"]} Mails, {counts["deleted"]} Prozesse gelöscht.'
            + (f' {nobody_assigned("receive_unassigned_processes")}' if counts['without_recipient'] else ''))

    def _entries(self):
        """Prozesse, zu denen es etwas zu melden gibt, der älteste zuerst."""
        processes = Process.objects.filter(
            Q(status=Process.RUNNING) | Q(start_reported_at__isnull=True) | Q(abort_report_pending=True)
        ).select_related('assignee').prefetch_related('steps', 'mails')
        entries = []
        for process in processes:
            entry = _Entry(process, type_label(process), started=process.start_reported_at is None,
                           aborted=process.abort_report_pending)
            if process.status == Process.RUNNING:
                entry.due = self._due_steps(process)
            if entry.started or entry.aborted or entry.due:
                self.counts.update(started=entry.started, aborted=entry.aborted, due=len(entry.due))
                entries.append(entry)
        return entries

    def _due_steps(self, process):
        """Offene fällige Schritte; lassen sie sich nicht ermitteln, ist Beginn oder Abbruch trotzdem zu melden."""
        name = _describe(process)
        try:
            with transaction.atomic():
                return [state for state in evaluate(build_context(process)).values() if state.overdue]
        except NotAssessable as reason:
            self.log(f'{name}: {reason}')
        except Exception as error:
            self._fail(name, error)
        return []

    def _by_recipient(self, entries):
        """Einträge je Person: an die zuständige, ohne solche an alle mit der Berechtigung dafür."""
        manager_ids = set(managers().values_list('pk', flat=True))
        substitutes = list(members_with_permission('receive_unassigned_processes'))
        by_recipient = defaultdict(list)
        for entry in entries:
            process = entry.process
            recipients = [process.assignee] if process.assignee_id in manager_ids else substitutes
            for member in recipients:
                by_recipient[member].append(entry)
            if not recipients:
                self.counts['without_recipient'] += 1
                self.log(f'{_describe(process)}: nicht gemeldet, Empfänger fehlen')
        return by_recipient

    def _send(self, member, entries):
        started = [entry for entry in entries if entry.started]
        aborted = [entry for entry in entries if entry.aborted]
        due = sorted(((entry, state) for entry in entries for state in entry.due), key=lambda pair: pair[1].due)
        name = f'Mail an Mitglied {member.pk}'
        if not self.preview:
            try:
                self._deliver(member, started, due, aborted)
            except Exception as error:
                self._fail(name, error)
                return
            # Erst nach dem Versand: Lieber meldet ein Abbruch dazwischen etwas doppelt als nie
            Process.objects.filter(pk__in=[entry.process.pk for entry in started], start_reported_at__isnull=True).update(
                start_reported_at=timezone.now())
            Process.objects.filter(pk__in=[entry.process.pk for entry in aborted]).update(abort_report_pending=False)
        self.counts['mails'] += 1
        ids = ', '.join(str(entry.process.pk) for entry in entries)
        self.log(f'{name}: {len(started)} neue Prozesse, {len(due)} fällige Schritte, {len(aborted)} Abbrüche '
                 f'(Prozess {ids})')

    @staticmethod
    def _deliver(member, started, due, aborted):
        parts = [(len(started), 'neu'), (len(due), 'fällig'), (len(aborted), 'abgebrochen')]
        subject = 'Prozesse: ' + ', '.join(f'{count} {word}' for count, word in parts if count)
        sent = EmailBuilder(member, subject, 'gartenberg/mails/processes.txt',
                            {'started': started, 'due': due, 'aborted': aborted}).send()
        if not sent:  # etwa wenn im Debug-Modus die Whitelist die Adresse entfernt
            raise MailNotSent('Das Mail-Backend hat die Mail nicht versendet.')

    def _delete_expired(self):
        ended = Process.objects.exclude(status=Process.RUNNING)
        for process in ended.filter(ended_at__lt=timezone.now() - Process.RETENTION):
            name = _describe(process)
            if not self.preview:
                try:
                    delete(process)
                except Exception as error:
                    self._fail(name, error)
                    continue
            self.counts['deleted'] += 1
            self.log(f'{name}: gelöscht')


def _describe(process, title=None):
    member = f'Mitglied {process.member_id}' if process.member_id else 'ohne Mitglied'
    return f'{title or f"Prozess {process.pk}"} («{process.type}», Gegenstand {process.subject_id}, {member})'
