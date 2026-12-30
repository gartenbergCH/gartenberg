"""Meldung von Abos, deren Daten sich widersprechen.

juntagrico vergleicht Bestandteile und Beitritte je nur mit dem Abo, nie miteinander. Ein Beitrittsdatum lässt sich deshalb
auch bei laufendem Abo leeren oder hinter die Aktivierung eines Bestandteils verschieben.
"""
from itertools import groupby

from django.db.models import Exists, Min, OuterRef, Subquery
from django.utils import timezone
from juntagrico.entity.member import SubscriptionMembership
from juntagrico.entity.subs import SubscriptionPart

from gartenberg.jobs.recipients import mail_to_permission


def inconsistent_parts():
    """Aktivierte Bestandteile, bis zu deren Aktivierung niemand beigetreten ist, mit `first_join` des Abos."""
    memberships = SubscriptionMembership.objects.filter(subscription=OuterRef('subscription'))
    return (
        SubscriptionPart.objects.filter(activation_date__lte=timezone.localdate())
        .filter(~Exists(memberships.filter(join_date__lte=OuterRef('activation_date'))))
        .annotate(first_join=Subquery(
            memberships.values('subscription').annotate(first=Min('join_date')).values('first')))
        .select_related('subscription__primary_member', 'type__bundle__category')
    )


def inconsistent_subscriptions():
    """Betroffene Abos mit ihren Bestandteilen, jene mit der ältesten Aktivierung zuerst."""
    parts = inconsistent_parts().order_by('subscription', 'activation_date', 'pk')
    subscriptions = [{'subscription': subscription, 'parts': list(group)}
                     for subscription, group in groupby(parts, key=lambda part: part.subscription)]
    return sorted(subscriptions, key=lambda row: (row['parts'][0].activation_date, row['subscription'].pk))


def report_inconsistent_subscriptions(log):
    """Mailt die inkonsistenten Abos, täglich, bis sie korrigiert sind."""
    rows = inconsistent_subscriptions()
    if not rows:
        return 'Keine inkonsistenten Abos.'
    for row in rows:
        log(f'Inkonsistent: Abo {row["subscription"].pk}')
    mailed = mail_to_permission(
        'receive_inconsistent_subscriptions', f'Inkonsistente Abos ({len(rows)})',
        'gartenberg/mails/inconsistent_subscriptions.txt', {'rows': rows}, log)
    return f'Inkonsistente Abos: {len(rows)}. {mailed.text}'
