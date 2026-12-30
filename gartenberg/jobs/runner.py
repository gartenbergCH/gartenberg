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
    """Führt alle fälligen Aufgaben aus, die für ihre Fälligkeit noch nicht liefen, und gibt deren Läufe zurück."""
    now = timezone.now()
    due = [(job, job.due_date(now)) for job in jobs.values()]
    runs = [run_job(job, due_date) for job, due_date in due if due_date]
    return [run for run in runs if run]


def run_job(job, due_date=None, preview=False):
    """Führt eine Aufgabe aus und gibt den Lauf zurück, `None`, wenn sie gerade läuft oder für `due_date` schon lief.

    Ohne `due_date` ist es ein Lauf von Hand, der unabhängig von früheren Läufen startet.
    """
    run = _create_run(job, due_date=due_date, preview=preview)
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
    # Das Ende bleibt leer, es ist nicht bekannt
    JobRun.objects.filter(job=job.name, status=JobRun.RUNNING, started_at__lt=now - JobRun.STALE_AFTER).update(
        status=JobRun.FAILED, result='Abgebrochen, bevor die Aufgabe zu Ende war.')
    try:
        with transaction.atomic():
            return JobRun.objects.create(job=job.name, started_at=now, **fields)
    except IntegrityError:
        return None


def _log_line(message):
    return f'{timezone.localtime():%H:%M:%S} {message}\n'


def _finish(job, run, status, result):
    run.status, run.result, run.finished_at = status, result, timezone.now()
    run.save()  # auch der Ablauf, falls die Aufgabe ihre Zeilen mit einer Transaktion zurückgerollt hat
    if status == JobRun.FAILED:
        _send_failure_mail(job, run)


def _send_failure_mail(job, run):
    """An die Mitglieder mit der Berechtigung, sonst an die Kontaktadresse: Ein Fehler soll nie unbemerkt bleiben."""
    try:
        EmailBuilder(
            members_with_permission('receive_job_failures') or [(Config.contacts('general'), None)],
            f'{"Vorschau der " if run.preview else ""}Aufgabe «{job.label}» fehlgeschlagen',
            'gartenberg/mails/job_failed.txt',
            {'job': job, 'run': run},
        ).send()
    except Exception:
        logger.exception('Fehlermail zur Aufgabe «%s» konnte nicht versendet werden', job.name)
