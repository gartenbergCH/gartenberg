"""Zeichnet Depotänderungen von Abos auf (`DepotChange`), siehe openspec: api-depot-changes.

Hängt am Speichern des Abos statt an den Depot-Signalen von juntagrico: Für Änderungen im Admin gibt es dort
kein Signal. Verglichen wird der Stand der Datenbank vor und nach dem Speichern, nicht jener der Instanz; eine
doppelte Bestätigung oder ein `save(update_fields=…)` ergibt so keine falschen Einträge.
"""
import logging

from django.db import transaction
from django.db.models.signals import post_save, pre_save
from django.utils import timezone
from juntagrico.entity.subs import Subscription

from .models import DepotChange

logger = logging.getLogger(__name__)


def connect():
    pre_save.connect(_remember, sender=Subscription, dispatch_uid='gartenberg_depot_change_remember')
    post_save.connect(_compare, sender=Subscription, dispatch_uid='gartenberg_depot_change_compare')


def _state(pk):
    """Depots des Abos gemäss Datenbank; `None`, wenn es das Abo noch nicht gibt."""
    return Subscription.objects.filter(pk=pk).values(
        'depot_id', 'depot__name', 'future_depot_id', 'future_depot__name').first()


def _remember(sender, instance, raw=False, **kwargs):
    instance._depot_state_known = False
    if raw:
        return
    instance._depot_state_read_at = timezone.now()
    try:
        with transaction.atomic():
            instance._depot_state = _state(instance.pk) if instance.pk else None
        instance._depot_state_known = True
    except Exception:
        logger.exception('Bisheriges Depot von Abo %s konnte nicht ermittelt werden', instance.pk)


def _compare(sender, instance, raw=False, **kwargs):
    if raw or not instance._depot_state_known:
        return
    try:
        # Savepoint: Ein Datenbankfehler hier darf eine umgebende Transaktion nicht unbrauchbar machen
        with transaction.atomic():
            _record(instance.pk, instance._depot_state, _state(instance.pk), instance._depot_state_read_at)
    except Exception:
        # Das Abo ist bereits gespeichert; ein Abbruch ergäbe nur eine irreführende Fehlermeldung
        logger.exception('Depotänderung von Abo %s konnte nicht aufgezeichnet werden', instance.pk)


def _record(subscription_id, before, after, read_at):
    """Vergleicht die Depots vor (gelesen um `read_at`) und nach dem Speichern."""
    now = timezone.now()
    depot = {'old_depot_id': after['depot_id'], 'old_depot_name': after['depot__name']}
    # Das aktuelle Depot als zukünftiges ist kein Wechsel (so nimmt ein Mitglied seine Meldung zurück)
    target = after['future_depot_id'] if after['future_depot_id'] != after['depot_id'] else None
    pending = DepotChange.objects.filter(DepotChange.STATUS_FILTERS[DepotChange.PENDING],
                                         subscription_id=subscription_id)

    changed = before and before['depot_id'] != after['depot_id']
    previous = {'old_depot_id': before['depot_id'], 'old_depot_name': before['depot__name']} if changed else {}
    # Auch ohne `changed`: holt eine Anwendung nach, die nicht aufgezeichnet werden konnte
    applied = pending.filter(new_depot_id=after['depot_id']).update(applied_at=now, **previous)
    if changed:
        # Ein gleichzeitiger Aufruf kann denselben Wechsel seit `read_at` schon aufgezeichnet haben
        if not applied and not DepotChange.objects.filter(
                subscription_id=subscription_id, new_depot_id=after['depot_id'], applied_at__gte=read_at).exists():
            DepotChange.objects.create(
                subscription_id=subscription_id, new_depot_id=after['depot_id'],
                new_depot_name=after['depot__name'], applied_at=now, **previous)
        pending.filter(new_depot_id=target).update(**depot)

    if target is None:
        pending.update(withdrawn_at=now)
        return
    pending.exclude(new_depot_id=target).update(withdrawn_at=now)
    if not pending.exists():
        DepotChange.objects.create(
            subscription_id=subscription_id, new_depot_id=target, new_depot_name=after['future_depot__name'],
            requested_at=now, **depot)
