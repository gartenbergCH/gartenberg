"""Ausführung der wiederkehrenden Aufgaben mit Sperre, Protokoll und Fehlermail."""
import logging
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from juntagrico.config import Config
from juntagrico.mailer import EmailBuilder

from gartenberg.jobs.recipients import members_with_permission
from gartenberg.jobs.registry import jobs
from gartenberg.models import JobRun

logger = logging.getLogger(__name__)


def run_due_jobs():
    """Führt alle fälligen Aufgaben aus, die für ihre Fälligkeit noch nicht liefen, und gibt deren Läufe zurück.

    Zuvor gehen Fehlermails früherer Läufe hinaus, die noch ausstehen.
    """
    _resend_failure_mails()
    now = timezone.now()
    due_jobs = [(job, job.due(now)) for job in jobs.values()]
    runs = [run_job(job, due.date, due.hour) for job, due in due_jobs if due]
    return [run for run in runs if run]


def run_job(job, due_date=None, due_hour=0, preview=False):
    """Führt eine Aufgabe aus und gibt den Lauf zurück, `None`, wenn sie gerade läuft oder für die Fälligkeit schon lief.

    Ohne `due_date` ist es ein Lauf von Hand, der unabhängig von früheren Läufen startet.
    """
    run = _create_run(job, due_date=due_date, due_hour=due_hour, preview=preview)
    return run and execute(job, run)


def start_in_background(job, user, preview=False):
    """Startet eine Aufgabe in einem eigenen Prozess und gibt den Lauf sofort zurück, `None`, wenn sie gerade läuft.

    Im Webprozess stiesse ein langsamer Lauf an dessen Zeitlimite und würde mittendrin beendet.
    """
    member = getattr(user, 'member', None)
    started_by = f'Mitglied {member.pk}' if member else f'Benutzerkonto {user.pk}'
    run = _create_run(job, preview=preview, log=_log_line(f'Gestartet von {started_by}'))
    if run:
        try:
            subprocess.Popen(
                [sys.executable, str(Path(settings.BASE_DIR, 'manage.py')), 'run_jobs', '--run', str(run.pk)],
                stdin=subprocess.DEVNULL, start_new_session=True)
        except OSError as error:
            logger.exception('Prozess für Aufgabe «%s» liess sich nicht starten', job.name)
            _finish(job, run, JobRun.FAILED, f'Der Prozess liess sich nicht starten: {error.strerror or error}')
    return run


def execute(job, run):
    """Führt die Aufgabe zum bereits angelegten Lauf aus und schliesst ihn ab."""
    def log(message):
        run.log += _log_line(message)
        run.save(update_fields=['log'])

    try:
        result, status = (job.preview if run.preview else job.run)(log) or '', JobRun.SUCCEEDED
    except Exception as exc:
        logger.exception('Aufgabe «%s» fehlgeschlagen', job.name)
        result, status = str(exc) or type(exc).__name__, JobRun.FAILED
    _finish(job, run, status, result)
    return run


def _create_run(job, **fields):
    """Legt den Lauf an, der zugleich die Sperre ist; `None`, wenn eine Bedingung des Modells ihn verhindert.

    Er wird vor der Aufgabe festgeschrieben: Stirbt der Prozess unterwegs, bleibt er auf «läuft», und die Aufgabe startet
    für diese Fälligkeit nicht nochmals automatisch.
    """
    now = timezone.now()
    JobRun.objects.filter(started_at__lt=now - JobRun.RETENTION).delete()
    _close_aborted_run(job, now)
    try:
        with transaction.atomic():
            return JobRun.objects.create(job=job.name, started_at=now, **fields)
    except IntegrityError:
        return None


def _log_line(message):
    return f'{timezone.localtime():%H:%M:%S} {message}\n'


def _finish(job, run, status, result):
    run.status, run.result, run.finished_at = status, result, timezone.now()
    run.failure_mail_pending = status == JobRun.FAILED and _is_to_be_reported(job, run)
    run.save()  # auch der Ablauf, falls die Aufgabe ihre Zeilen mit einer Transaktion zurückgerollt hat
    if run.failure_mail_pending:
        _send_failure_mail(run)


def _close_aborted_run(job, now):
    """Schliesst einen Lauf ab, dessen Prozess unterwegs beendet wurde, und meldet ihn wie jeden Fehler."""
    aborted = JobRun.objects.filter(job=job.name, status=JobRun.RUNNING, started_at__lt=now - JobRun.STALE_AFTER)
    for run in aborted:
        run.result = 'Abgebrochen, bevor die Aufgabe zu Ende war.'
        # Das Ende bleibt leer, es ist nicht bekannt. `aborted` nochmals, falls ihn inzwischen jemand abgeschlossen hat
        if aborted.filter(pk=run.pk).update(
                status=JobRun.FAILED, result=run.result, failure_mail_pending=_is_to_be_reported(job, run)):
            _send_failure_mail(run)


def _is_to_be_reported(job, run):
    """Jeder Fehler, ausser wenn bei einer stündlichen Aufgabe schon der vorangehende automatische Lauf fehlschlug."""
    if not job.hourly or run.due_date is None:
        return True
    previous = JobRun.objects.filter(job=run.job, due_date__isnull=False, started_at__lt=run.started_at)
    return previous.order_by('-started_at').values_list('status', flat=True).first() != JobRun.FAILED


def _resend_failure_mails():
    """Holt Fehlermails nach, deren Versand scheiterte, die älteste zuerst."""
    for run in JobRun.objects.filter(failure_mail_pending=True).order_by('started_at'):
        if not _send_failure_mail(run):
            break  # alle gehen an dieselben Personen, die übrigen scheiterten ebenso


def _send_failure_mail(run):
    """Versendet die ausstehende Fehlermail des Laufs; `False`, wenn das scheitert und sie ausstehend bleibt.

    Sie geht an die Mitglieder mit der Berechtigung, sonst an die Kontaktadresse: Ein Fehler soll nie unbemerkt bleiben.
    """
    with transaction.atomic():
        # Die Sperre verhindert, dass zwei gleichzeitige Auslösungen dieselbe Mail versenden
        pending = JobRun.objects.select_for_update(skip_locked=True).filter(pk=run.pk, failure_mail_pending=True)
        if not pending.first():
            return True
        label = jobs[run.job].label if run.job in jobs else run.job
        try:
            EmailBuilder(
                members_with_permission('receive_job_failures') or [(Config.contacts('general'), None)],
                f'{"Vorschau der " if run.preview else ""}Aufgabe «{label}» fehlgeschlagen',
                'gartenberg/mails/job_failed.txt',
                {'label': label, 'run': run},
            ).send()
        except Exception:
            # Hier abgefangen statt ausserhalb: Das Protokoll der beobachteten Adressen soll nicht zurückgerollt werden
            logger.exception('Fehlermail zur Aufgabe «%s» konnte nicht versendet werden', run.job)
            return False
        JobRun.objects.filter(pk=run.pk).update(failure_mail_pending=False)
    return True
