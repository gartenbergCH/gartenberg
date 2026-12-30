"""Migrationen von GartenBerg passen zu den Modellen."""
from io import StringIO

from django.core.management import call_command
from django.test import TestCase


class MissingMigrationsTest(TestCase):
    def test_models_have_migrations(self):
        # Nur die eigene App: billing und assignment-request übernehmen übersetzte Texte und das Vokabular in ihre
        # Feldbezeichnungen, deshalb meldet Django dort dauernd Abweichungen, ohne dass sich das Schema unterscheidet.
        output = StringIO()
        try:
            call_command('makemigrations', 'gartenberg', check=True, dry_run=True, stdout=output)
        except SystemExit:
            self.fail(f'Migration fehlt (tooling/docker.sh manage makemigrations gartenberg):\n{output.getvalue()}')
