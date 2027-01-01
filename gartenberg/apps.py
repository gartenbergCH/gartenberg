from django.apps import AppConfig
from django.utils.module_loading import autodiscover_modules


class GartenbergConfig(AppConfig):
    name = 'gartenberg'
    default_auto_field = 'django.db.models.BigAutoField'

    def ready(self):
        # Läuft nach dem Admin-Autodiscover (JuntagricoAdminConfig steht in INSTALLED_APPS zuerst), die
        # juntagrico-Admins sind hier also registriert. gartenberg/admin.py wird dagegen vor juntagrico/admin.py geladen.
        from gartenberg import assignment_admin, bill_admin, depot_changes
        from gartenberg.processes import types
        assignment_admin.install()
        bill_admin.install()
        depot_changes.connect()
        types.install()  # vor den Aufgaben, die mit den Prozessarten arbeiten
        autodiscover_modules('scheduled')  # registriert die wiederkehrenden Aufgaben (gartenberg/jobs)
