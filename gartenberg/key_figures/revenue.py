"""Aboumsatz, näherungsweise aus den Preisen der Abo-Typen und den Zuschlägen errechnet."""
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings

# Abos beginnen am Monatsanfang und enden am Monatsende; abweichende Daten werden auf die nächste Grenze gerundet
FIRST_DAY_COUNTED_NEXT_MONTH = 16
FIRST_DAY_COUNTING_FULL_MONTH = 15


def _month(date):
    """Fortlaufende Nummer des Monats."""
    return date.year * 12 + date.month - 1


def _first_month(part):
    return _month(part.span.start) + (part.span.start.day >= FIRST_DAY_COUNTED_NEXT_MONTH)


def _end_month(part, siblings):
    """Erster Monat, der nicht mehr zählt; None, solange der Bestandteil läuft.

    `siblings` sind die Gemüse-Bestandteile desselben Abos. Folgt einer nach, zählt der Bestandteil bis zu dessen
    Beginn, damit ein Ferienstop den Umsatz nicht mindert.
    """
    end = part.span.end
    if end is None:
        return None
    successor = next((p for p in siblings if p.id != part.id and p.span.start >= end), None)
    if successor:
        return _first_month(successor)
    return _month(end) + (end.day >= FIRST_DAY_COUNTING_FULL_MONTH)


def price_in_year(type_name, current_price, year):
    """Preis eines Abo-Typs im Jahr: der frühere, solange er galt, sonst der aktuelle."""
    for last_year, prices in sorted(settings.FORMER_SUBSCRIPTION_PRICES.items()):
        if year <= last_year and type_name in prices:
            return Decimal(prices[type_name])
    return current_price


def subscription_revenue(data, day):
    """Umsatz vom Januar bis und mit dem Monat des Stichtags in ganzen Franken."""
    first = day.year * 12
    end = _month(day) + 1
    yearly_price_months = Decimal(0)
    total = sum((s.amount for s in data.surcharges if s.date.year == day.year and s.date <= day), Decimal(0))
    for part in data.parts:
        is_vegetable = part.category == settings.VEGETABLE_CATEGORY_NAME
        if not is_vegetable and part.category != settings.FARM_PRODUCT_CATEGORY_NAME:
            continue
        price = price_in_year(part.type_name, part.price, day.year)
        part_start = _first_month(part)
        if part.is_trial:
            # Der Preis gilt für die ganze Probezeit
            if first <= part_start < end:
                total += price
            continue
        part_end = _end_month(part, data.vegetable_parts[part.subscription_id] if is_vegetable else ())
        months = (end if part_end is None else min(part_end, end)) - max(part_start, first)
        yearly_price_months += price * max(months, 0)
    return (total + yearly_price_months / 12).quantize(Decimal(1), ROUND_HALF_UP)
