from django.core.management.base import BaseCommand, CommandError

from gartenberg.jobs.registry import jobs
from gartenberg.jobs.runner import execute, run_due_jobs, run_job
from gartenberg.models import JobRun


class Command(BaseCommand):
    help = 'Führt die fälligen Aufgaben aus, mit Name genau diese Aufgabe sofort.'

    def add_arguments(self, parser):
        parser.add_argument('name', nargs='?', help='Name der Aufgabe, die sofort laufen soll')
        parser.add_argument('--preview', action='store_true', help='nur zeigen, was die Aufgabe ändern würde')
        parser.add_argument('--run', type=int, metavar='ID',
                            help='den in der Datenverwaltung angelegten Lauf ausführen (interner Aufruf)')

    def handle(self, *args, name=None, preview=False, run=None, **options):
        if run is not None:
            if name or preview:
                raise CommandError('--run lässt sich nicht mit einer Aufgabe oder --preview verbinden.')
            runs = [self._execute(run)]
        elif name is not None:
            runs = [self._run(name, preview)]
        elif preview:
            raise CommandError('--preview braucht den Namen einer Aufgabe.')
        else:
            runs = run_due_jobs()

        for run in runs:
            self.stdout.write(f'{run.job}: {run.get_status_display()} – {run.result}')
        if any(run.status == JobRun.FAILED for run in runs):
            raise CommandError('Mindestens eine Aufgabe ist fehlgeschlagen.')

    def _job(self, name):
        if name not in jobs:
            raise CommandError(f'Unbekannte Aufgabe «{name}». Vorhanden: {", ".join(sorted(jobs)) or "keine"}')
        return jobs[name]

    def _run(self, name, preview):
        job = self._job(name)
        if preview and not job.has_preview:
            raise CommandError(f'Die Aufgabe «{name}» bietet keine Vorschau an.')
        run = run_job(job, preview=preview)
        if run is None:
            raise CommandError(f'Die Aufgabe «{name}» läuft bereits.')
        self.stdout.write(run.log, ending='')
        return run

    def _execute(self, pk):
        run = JobRun.objects.filter(pk=pk, status=JobRun.RUNNING).first()
        if run is None:
            raise CommandError(f'Es gibt keinen offenen Lauf {pk}.')
        return execute(self._job(run.job), run)
