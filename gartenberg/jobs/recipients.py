"""Mails, die eine Aufgabe an zuständige Personen versendet."""
from typing import NamedTuple

from django.contrib.auth.models import Permission
from juntagrico.entity.member import Member
from juntagrico.mailer import EmailBuilder


class MailNotSent(Exception):
    """Der Versand ist gescheitert; der Text nennt nur die Art des Fehlers, `__cause__` den Fehler selbst."""


class Mailing(NamedTuple):
    recipients: int
    text: str  # Satz fürs Ergebnis der Aufgabe


def members_with_permission(codename):
    """Aktive Mitglieder, denen die Berechtigung am Benutzer oder über eine Gruppe zugewiesen ist.

    Superuser ohne Zuweisung sind bewusst nicht dabei: Sie dürfen alles, wollen aber nicht jede Meldung.
    """
    return Member.objects.by_permission(codename).active().filter(user__is_active=True)


def nobody_assigned(codename):
    """Satz fürs Ergebnis einer Aufgabe, deren Meldung niemand erhält."""
    return f'Die Berechtigung «{Permission.objects.get(codename=codename).name}» ist niemandem zugewiesen.'


def mail_to_permission(codename, subject, template, context, log):
    """Mailt allen, denen die Berechtigung zugewiesen ist, und gibt ein `Mailing` zurück.

    Ist sie niemandem zugewiesen, ist das kein Fehler: So ist es vor der Einführung einer Meldung.
    """
    try:
        recipients = list(members_with_permission(codename))
        if not recipients:
            log('Keine Mail versendet: Empfänger fehlen.')
            return Mailing(0, f'Keine Mail versendet: {nobody_assigned(codename)}')
        EmailBuilder(recipients, subject, template, context).send()
    except Exception as error:
        # Der Text eines Mailfehlers nennt vereinzelt die Adressen der Empfänger
        raise MailNotSent(f'Mail nicht versendet ({type(error).__name__}).') from error
    log(f'Mail an Mitglied {", ".join(str(member.pk) for member in recipients)}')
    return Mailing(len(recipients), f'Mail an {len(recipients)} Empfänger.')
