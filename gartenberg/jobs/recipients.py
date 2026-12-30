"""Empfänger der Mails, die eine Aufgabe an zuständige Personen versendet."""
from juntagrico.entity.member import Member


def members_with_permission(codename):
    """Aktive Mitglieder, denen die Berechtigung am Benutzer oder über eine Gruppe zugewiesen ist.

    Superuser ohne Zuweisung sind bewusst nicht dabei: Sie dürfen alles, wollen aber nicht jede Meldung.
    """
    return Member.objects.by_permission(codename).active().filter(user__is_active=True)
