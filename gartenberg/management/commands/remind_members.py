from juntagrico.management.commands import remind_members

from gartenberg.jobs.runner import run_due_jobs


class Command(remind_members.Command):
    """juntagricos Kommando, das zusätzlich die fälligen Aufgaben auslöst.

    Das Hosting bietet nur eine feste Liste von Cronjobs an; dieser läuft stündlich. Django nimmt dieses Kommando,
    weil `gartenberg` in INSTALLED_APPS vor `juntagrico` steht.
    """
    help = remind_members.Command.help + 'Afterwards runs the due scheduled jobs of GartenBerg.'

    def handle(self, *args, **options):
        try:
            super().handle(*args, **options)
        finally:
            run_due_jobs()
