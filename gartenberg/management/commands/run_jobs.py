from django.core.management.base import BaseCommand, CommandError

from gartenberg.jobs.registry import jobs
from gartenberg.jobs.runner import run_due_jobs, run_job
from gartenberg.models import JobRun


class Command(BaseCommand):
    help = 'Führt die fälligen Aufgaben aus, mit Name genau diese Aufgabe sofort.'

    def add_arguments(self, parser):
        parser.add_argument('name', nargs='?', help='Name der Aufgabe, die sofort laufen soll')

    def handle(self, *args, name=None, **options):
        if name is None:
            runs = run_due_jobs()
        elif name in jobs:
            runs = [run_job(jobs[name])]
        else:
            raise CommandError(f'Unbekannte Aufgabe «{name}». Vorhanden: {", ".join(sorted(jobs)) or "keine"}')

        for run in runs:
            self.stdout.write(f'{run.job}: {run.get_status_display()} – {run.result}')
        if any(run.status == JobRun.FAILED for run in runs):
            raise CommandError('Mindestens eine Aufgabe ist fehlgeschlagen.')
