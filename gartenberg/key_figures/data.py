"""Betriebsdaten für die Kennzahlen, je Tabelle mit einer einzigen Abfrage geladen."""
import datetime
from collections import defaultdict
from decimal import Decimal
from functools import cached_property
from typing import NamedTuple

from django.conf import settings
from django.utils import timezone

from juntagrico.entity.jobs import Assignment, Job
from juntagrico.entity.member import SubscriptionMembership
from juntagrico.entity.share import Share
from juntagrico.entity.subs import Subscription, SubscriptionAbsence, SubscriptionPart, SubscriptionSurcharge
from juntagrico.entity.subtypes import SubscriptionCategory, SubscriptionType


class Span(NamedTuple):
    """Zeitraum mit eingeschlossenen Randtagen; ohne Ende läuft er weiter, ohne Beginn hat er nie begonnen."""
    start: datetime.date | None
    end: datetime.date | None = None

    def includes(self, day):
        return self.start is not None and self.start <= day and (self.end is None or self.end >= day)


class SubscriptionRow(NamedTuple):
    id: int
    span: Span
    primary_member_id: int | None


class PartRow(NamedTuple):
    id: int
    subscription_id: int
    span: Span  # der Beginn ist immer gesetzt
    category: str | None
    bundle: str
    type_name: str
    price: Decimal
    required_assignments: Decimal
    is_trial: bool


class MembershipRow(NamedTuple):
    subscription_id: int
    member_id: int
    span: Span


class ShareRow(NamedTuple):
    member_id: int
    span: Span  # von der Bezahlung bis «Gekündigt auf»


class SurchargeRow(NamedTuple):
    subscription_id: int
    date: datetime.date
    amount: Decimal
    required_assignments: Decimal


class AssignmentRow(NamedTuple):
    day: datetime.date
    member_id: int
    amount: Decimal


def _exact(value):
    """Gleitkommawert der Datenbank als Dezimalzahl (0.1 bleibt 0.1)."""
    return Decimal(str(value))


def _local_day(time):
    return timezone.localtime(time).date()


class OperatingData:
    """Lädt jede Tabelle erst, wenn sie gebraucht wird, und dann genau einmal. Tests setzen die Attribute direkt."""

    @cached_property
    def subscriptions(self):
        rows = Subscription.objects.order_by('pk').values_list(
            'pk', 'activation_date', 'deactivation_date', 'primary_member_id')
        return [SubscriptionRow(pk, Span(start, end), member) for pk, start, end, member in rows]

    @cached_property
    def parts(self):
        """Aktivierte Bestandteile, nach Beginn geordnet."""
        rows = SubscriptionPart.objects.filter(activation_date__isnull=False).order_by('activation_date', 'pk').values_list(
            'pk', 'subscription_id', 'activation_date', 'deactivation_date', 'type__bundle__category__name',
            'type__bundle__long_name', 'type__name', 'type__price', 'type__required_assignments', 'type__trial_days')
        return [
            PartRow(pk, subscription, Span(start, end), category, bundle, name, price, _exact(required), trial_days > 0)
            for pk, subscription, start, end, category, bundle, name, price, required, trial_days in rows
        ]

    @cached_property
    def memberships(self):
        rows = SubscriptionMembership.objects.values_list('subscription_id', 'member_id', 'join_date', 'leave_date')
        return [MembershipRow(subscription, member, Span(join, leave)) for subscription, member, join, leave in rows]

    @cached_property
    def shares(self):
        rows = Share.objects.values_list('member_id', 'paid_date', 'termination_date')
        return [ShareRow(member, Span(paid, end)) for member, paid, end in rows]

    @cached_property
    def absences(self):
        return [Span(start, end) for start, end in SubscriptionAbsence.objects.values_list('start_date', 'end_date')]

    @cached_property
    def surcharges(self):
        rows = SubscriptionSurcharge.objects.values_list('subscription_id', 'date', 'amount', 'required_assignments')
        return [SurchargeRow(subscription, date, amount, _exact(required)) for subscription, date, amount, required in rows]

    @cached_property
    def job_days(self):
        """Tage aller nicht abgesagten Einsätze, auch der unbesetzten."""
        return [_local_day(time) for time in Job.objects.filter(canceled=False).values_list('time', flat=True)]

    @cached_property
    def assignments(self):
        rows = Assignment.objects.filter(job__canceled=False).values_list('job__time', 'member_id', 'amount')
        return [AssignmentRow(_local_day(time), member, _exact(amount)) for time, member, amount in rows]

    # --- abgeleitet, damit nicht jeder Stichtag neu gruppiert ---

    @cached_property
    def vegetable_parts(self):
        """Gemüse-Bestandteile je Abo, nach Beginn geordnet."""
        return self._by_subscription(p for p in self.parts if p.category == settings.VEGETABLE_CATEGORY_NAME)

    @cached_property
    def parts_by_subscription(self):
        return self._by_subscription(self.parts)

    @cached_property
    def memberships_by_member(self):
        result = defaultdict(list)
        for membership in self.memberships:
            result[membership.member_id].append(membership)
        return result

    @cached_property
    def primary_memberships(self):
        """Zeiträume, in denen der Hauptbezüger dem Abo angehört, je Abo."""
        primary = {(s.id, s.primary_member_id) for s in self.subscriptions}
        result = defaultdict(list)
        for m in self.memberships:
            if (m.subscription_id, m.member_id) in primary:
                result[m.subscription_id].append(m.span)
        return result

    @staticmethod
    def _by_subscription(parts):
        result = defaultdict(list)
        for part in parts:
            result[part.subscription_id].append(part)
        return result


def missing_names():
    """Namen aus den Einstellungen, zu denen es keine Kategorie bzw. keinen Abo-Typ (mehr) gibt."""
    categories = [settings.VEGETABLE_CATEGORY_NAME, settings.FARM_PRODUCT_CATEGORY_NAME]
    types = [*settings.BASKET_SIZES, *(name for prices in settings.FORMER_SUBSCRIPTION_PRICES.values() for name in prices)]
    known_categories = set(SubscriptionCategory.objects.values_list('name', flat=True))
    known_types = set(SubscriptionType.objects.values_list('name', flat=True))
    return (
        [f'Kategorie «{name}»' for name in categories if name not in known_categories]
        + [f'Abo-Typ «{name}»' for name in dict.fromkeys(types) if name not in known_types]
    )
