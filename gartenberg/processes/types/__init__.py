"""Die Prozessarten, je eine in einem eigenen Modul."""
from django.conf import settings

from gartenberg.processes.registry import register
from gartenberg.processes.types.example import ExampleProcess


def install():
    """Registriert die Prozessarten (`registry.register`); eine fehlerhafte Definition verhindert den Start."""
    if settings.EXAMPLE_PROCESS:
        register(ExampleProcess())
