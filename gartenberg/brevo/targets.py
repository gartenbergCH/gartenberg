"""Sollbestand der Verteilerlisten aus den Betriebsdaten."""
from dataclasses import dataclass

from django.db.models import Q, TextChoices
from juntagrico.entity.member import Member, SubscriptionMembership
from juntagrico.entity.share import Share
from juntagrico.entity.subs import Subscription


class Role(TextChoices):
    """Verteilerliste, auf die ein Mitglied gehört, in der Rangfolge: Es gilt die erste zutreffende."""
    MAIN = 'main', 'Hauptbezüger'
    CO = 'co', 'Nebenbezüger'
    NO_SUBSCRIPTION = 'no-subscription', 'Genossenschafter ohne Abo'
    INTERESTED = 'interested', 'Interessierte'


@dataclass(frozen=True)
class Person:
    member_id: int
    first_name: str
    last_name: str
    email: str
    role: Role | None


def load_people(today):
    """Alle Mitglieder nach E-Mail-Adresse, auch jene ohne Rolle: Über sie findet man die Id zu einem Kontakt.

    Erster und letzter Tag zählen überall dazu. juntagricos `active()` und `joined()` zählen den letzten Tag anders.
    """
    def open_until(field):
        return Q(**{f'{field}__isnull': True}) | Q(**{f'{field}__gte': today})

    members_by_role = {
        # Auch bestellte, noch nicht aktivierte Abos
        Role.MAIN: Subscription.objects.filter(open_until('deactivation_date')).values_list('primary_member', flat=True),
        Role.CO: SubscriptionMembership.objects.filter(
            open_until('leave_date'), open_until('subscription__deactivation_date'),
            join_date__lte=today, subscription__activation_date__lte=today).values_list('member', flat=True),
        Role.NO_SUBSCRIPTION: Share.objects.filter(
            open_until('payback_date'), paid_date__lte=today).values_list('member', flat=True),
        Role.INTERESTED: SubscriptionMembership.objects.filter(
            subscription__deactivation_date__lt=today).values_list('member', flat=True),
    }
    roles = {}
    for role, members in members_by_role.items():
        for pk in members:
            roles.setdefault(pk, role)
    return {
        email.lower(): Person(pk, first_name, last_name, email.lower(), roles.get(pk))
        for pk, first_name, last_name, email in
        Member.objects.order_by('pk').values_list('pk', 'first_name', 'last_name', 'email')
    }
