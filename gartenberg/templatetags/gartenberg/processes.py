from django import template

from gartenberg.processes.access import can_manage

register = template.Library()


@register.filter
def can_manage_processes(user):
    """Für den Menüpunkt statt `perms`, das für Superuser immer wahr ist. `user` fehlt auf Fehlerseiten."""
    return bool(user) and can_manage(user)
