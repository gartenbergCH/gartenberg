"""Kennzahlen eines Jahres zu einem Stichtag.

Zeitraumbezogene Kennzahlen zählen vom 1. Januar bis und mit Stichtag, Bestände den Zustand am Stichtag.
Regeln: openspec/specs/key-figures-yearly.
"""
import calendar
import datetime
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

from django.conf import settings

from gartenberg.key_figures.history import active_subscriptions, first_share_day, first_subscription_day
from gartenberg.key_figures.revenue import subscription_revenue

ONE_DAY = datetime.timedelta(days=1)


@dataclass
class YearFigures:
    """Kennzahlen eines Jahres; None heisst «nicht bestimmbar» und ist etwas anderes als null."""
    day: datetime.date
    regular_started: int
    trials_started: int
    canceled: int
    upgrades: int
    downgrades: int
    holiday_stops: int
    trials_extended_percent: Decimal | None
    cooperative_members: int
    active_subscriptions: int
    basket_sizes: Counter
    harvest_shares: Decimal
    farm_products: Counter  # (Paket, Abo-Typ) -> Anzahl
    revenue: Decimal
    # Ohne erfasste Einsätze im Jahr bleiben alle leer
    assignments_done: Decimal | None = None
    assignments_required: int | None = None
    assignments_missing: int | None = None
    obligation_met_percent: Decimal | None = None
    saturdays: int | None = None
    saturday_assignments: int | None = None

    @property
    def year(self):
        return self.day.year


def reporting_dates(data, today):
    """Stichtage vom ersten Betriebsjahr bis heute: jeweils der 31.12., im laufenden Jahr der heutige Tag."""
    first = min((day for day in (first_subscription_day(data), first_share_day(data)) if day), default=None)
    if first is None:
        return []
    return [datetime.date(year, 12, 31) for year in range(first.year, today.year)] + [today] * (first <= today)


def year_figures(data, day):
    period = _Period(day)
    trials_ended, trials_extended = _trials(data, period)
    upgrades, downgrades = _size_changes(data, period)
    trial_starts = _starts(data, period)
    sizes = _basket_sizes(data, day)
    return YearFigures(
        day=day,
        regular_started=trial_starts[False],
        trials_started=trial_starts[True],
        canceled=sum(period.contains(s.span.end) for s in data.subscriptions),
        upgrades=upgrades,
        downgrades=downgrades,
        holiday_stops=_holiday_stops(data, period),
        trials_extended_percent=_percent(trials_extended, trials_ended),
        cooperative_members=len({s.member_id for s in data.shares if s.span.includes(day)}),
        active_subscriptions=active_subscriptions(data, day),
        basket_sizes=sizes,
        harvest_shares=sum((Decimal(settings.BASKET_SIZES[name]) * n for name, n in sizes.items()), Decimal(0)),
        farm_products=Counter(
            (p.bundle, p.type_name) for p in data.parts
            if p.category == settings.FARM_PRODUCT_CATEGORY_NAME and p.span.includes(day)),
        revenue=subscription_revenue(data, day),
        **_assignment_figures(data, period),
    )


class _Period:
    """1. Januar bis und mit Stichtag."""

    def __init__(self, day):
        self.start = datetime.date(day.year, 1, 1)
        self.end = day
        self.days_in_year = 365 + calendar.isleap(day.year)

    def contains(self, date):
        return date is not None and self.start <= date <= self.end


def _percent(part, whole):
    if not whole:
        return None
    return (Decimal(part) * 100 / whole).quantize(Decimal('0.1'), ROUND_HALF_UP)


def round_half_up(value):
    """Mathematisch auf eine ganze Zahl gerundet; round() rundet 0.5 zur geraden Zahl. Nur für Werte ab null."""
    return int(value + Fraction(1, 2))


# --- Abos --------------------------------------------------------------

def _effective_end(part, siblings):
    """Beginnt am letzten Tag bereits der nächste Bestandteil des Abos, endet dieser am Vortag."""
    end = part.span.end
    if end and any(p.id != part.id and p.span.start == end for p in siblings):
        return end - ONE_DAY
    return end


def _successor(part, siblings):
    """Der erste Bestandteil desselben Abos, der ab dem Ende dieses Bestandteils beginnt."""
    if part.span.end is None:
        return None
    return next((p for p in siblings if p.id != part.id and p.span.start >= part.span.end), None)


def _starts(data, period):
    """Gestartete Abos nach «startet als Probeabo»; Abos ohne Gemüse-Bestandteil zählen nicht."""
    return Counter(
        data.vegetable_parts[s.id][0].is_trial
        for s in data.subscriptions if period.contains(s.span.start) and data.vegetable_parts[s.id]
    )


def _size_changes(data, period):
    upgrades = downgrades = 0
    sizes = settings.BASKET_SIZES
    for parts in data.vegetable_parts.values():
        for part in parts:
            successor = _successor(part, parts)
            if not successor or part.is_trial or successor.is_trial or not period.contains(successor.span.start):
                continue
            if part.type_name in sizes and successor.type_name in sizes:
                before, after = Decimal(sizes[part.type_name]), Decimal(sizes[successor.type_name])
                upgrades += after > before
                downgrades += after < before
    return upgrades, downgrades


def _one_month_later(date):
    year, month = divmod(date.year * 12 + date.month, 12)
    return datetime.date(year, month + 1, min(date.day, calendar.monthrange(year, month + 1)[1]))


def _holiday_stops(data, period):
    """Absenzen; vor deren Einführung wurden Ferienstops als Unterbruch zwischen zwei Bestandteilen erfasst."""
    stops = [(absence.start, absence.end) for absence in data.absences]
    for parts in data.vegetable_parts.values():
        for part in parts:
            successor = _successor(part, parts)
            if successor and successor.span.start >= _one_month_later(part.span.end):
                stops.append((part.span.end, successor.span.start))
    return sum(start <= period.end and end >= period.start for start, end in stops)


def _trials(data, period):
    """Im Zeitraum beendete Probeabos und wie viele davon in ein reguläres Abo übergingen."""
    ended = extended = 0
    for parts in data.vegetable_parts.values():
        trials = [p for p in parts if p.is_trial]
        if not trials or any(p.span.end is None for p in trials) or not period.contains(max(p.span.end for p in trials)):
            continue
        ended += 1
        extended += any(not p.is_trial and p.span.start >= trials[0].span.start for p in parts)
    return ended, extended


def _basket_sizes(data, day):
    return Counter(
        part.type_name
        for parts in data.vegetable_parts.values() for part in parts
        if part.type_name in settings.BASKET_SIZES and not part.is_trial
        and part.span.start <= day and ((end := _effective_end(part, parts)) is None or end >= day)
    )


# --- Arbeitseinsätze ---------------------------------------------------

@dataclass
class _Obligation:
    """Einsatzpflicht eines Abos im Zeitraum."""
    required: Fraction
    done: Fraction

    @property
    def rounded(self):
        return round_half_up(max(self.required, 0))

    @property
    def missing(self):
        return round_half_up(max(self.rounded - self.done, 0))


def _required(data, period):
    """Soll je Abo mit einem Gemüse-Bestandteil im Zeitraum."""
    result = defaultdict(Fraction)
    for subscription_id, parts in data.vegetable_parts.items():
        for part in parts:
            last = min(_effective_end(part, parts) or period.end, period.end)
            days = (last - max(part.span.start, period.start)).days + 1
            if days > 0:
                result[subscription_id] += Fraction(part.required_assignments) * days / period.days_in_year
    for surcharge in data.surcharges:
        if surcharge.subscription_id in result and period.contains(surcharge.date):
            result[surcharge.subscription_id] += Fraction(surcharge.required_assignments)
    return result


def _done(data, assignments):
    """Geleistete Einsätze je Abo, dem die Person am Tag des Einsatzes angehörte."""
    result = defaultdict(Fraction)
    for assignment in assignments:
        for membership in data.memberships_by_member[assignment.member_id]:
            if membership.span.includes(assignment.day):
                result[membership.subscription_id] += Fraction(assignment.amount)
    return result


def _obligations(data, period, assignments):
    """Einsatzpflicht je Abo mit einem Gemüse-Bestandteil im Zeitraum, ohne Abos mit gerundetem Soll null."""
    done = _done(data, assignments)
    result = {
        subscription_id: _Obligation(required, done[subscription_id])
        for subscription_id, required in _required(data, period).items()
    }
    return {subscription_id: o for subscription_id, o in result.items() if o.rounded > 0}


def _assignment_figures(data, period):
    if not any(period.contains(day) for day in data.job_days):
        return {}
    assignments = [a for a in data.assignments if period.contains(a.day)]
    obligations = _obligations(data, period, assignments)
    running = {s.id for s in data.subscriptions if s.span.includes(period.end)}
    rated = [o for subscription_id, o in obligations.items() if subscription_id in running]
    saturdays = [a.day for a in assignments if a.day.weekday() == calendar.SATURDAY]
    return {
        'assignments_done': sum((a.amount for a in assignments), Decimal(0)),
        'assignments_required': sum(o.rounded for o in obligations.values()),
        'assignments_missing': sum(o.missing for o in obligations.values()),
        'obligation_met_percent': _percent(sum(o.missing == 0 for o in rated), len(rated)),
        'saturdays': len(set(saturdays)),
        'saturday_assignments': len(saturdays),
    }
