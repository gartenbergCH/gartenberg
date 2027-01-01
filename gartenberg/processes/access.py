"""Zugriff auf die Prozesse: nur mit ausdrücklicher Zuweisung, nie über `has_perm`, das für Superuser immer wahr ist."""
from gartenberg.jobs.recipients import members_with_permission


def managers():
    """Mitglieder, die Prozesse bearbeiten dürfen und denen sich Prozesse zuweisen lassen."""
    return members_with_permission('manage_processes')


def can_manage(user):
    return managers().filter(user_id=user.pk).exists()


def unassigned(processes):
    """Prozesse ohne zuständige Person, auch jene, deren zuständige Person keinen Zugriff mehr hat."""
    return processes.exclude(assignee__in=managers())
