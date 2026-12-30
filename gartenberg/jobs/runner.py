"""Ausführung der wiederkehrenden Aufgaben mit Sperre, Protokoll und Fehlermail."""
import logging

from django.db import IntegrityError, transaction
from django.utils import timezone
from juntagrico.config import Config
from juntagrico.mailer import EmailBuilder

from gartenberg.jobs.registry import jobs
from gartenberg.models import JobRun

log = logging.getLogger(__name__)


def run_due_jobs():
    """Führt alle fälligen Aufgaben aus, die heute noch nicht liefen, und gibt deren Läufe zurück."""
    now = timezone.now()
    due = [(job, job.due_date(now)) for job in jobs.values()]
    runs = [run_job(job, due_date) for job, due_date in due if due_date]
    return [run for run in runs if run]


def run_job(job, due_date=None):
    """Führt eine Aufgabe aus und gibt den Lauf zurück, `None`, wenn sie für `due_date` schon lief oder läuft.

    Ohne `due_date` ist es ein Lauf von Hand, der unabhängig von anderen Läufen startet.
    """
    # Der Eintrag ist zugleich die Sperre und wird vor der Aufgabe festgeschrieben: Stirbt der Prozess
    # unterwegs, bleibt er auf «läuft», und die Aufgabe startet an diesem Tag nicht nochmals.
    try:
        with transaction.atomic():
            run = JobRun.objects.create(job=job.name, due_date=due_date, started_at=timezone.now())
    except IntegrityError:
        return None
    JobRun.objects.filter(started_at__lt=run.started_at - JobRun.RETENTION).delete()

    try:
        run.result = job.run() or ''
        run.status = JobRun.SUCCEEDED
    except Exception as exc:
        log.exception('Aufgabe «%s» fehlgeschlagen', job.name)
        run.result = str(exc) or type(exc).__name__
        run.status = JobRun.FAILED
    run.finished_at = timezone.now()
    run.save()

    if run.status == JobRun.FAILED:
        _send_failure_mail(job, run)
    return run


def _send_failure_mail(job, run):
    try:
        EmailBuilder(
            [(Config.contacts('general'), None)],
            f'Aufgabe «{job.label}» fehlgeschlagen',
            'gartenberg/mails/job_failed.txt',
            {'job': job, 'run': run},
        ).send()
    except Exception:
        log.exception('Fehlermail zur Aufgabe «%s» konnte nicht versendet werden', job.name)
