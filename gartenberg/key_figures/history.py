"""Bestände an einem Tag und ihr Verlauf über einen Zeitraum."""
import calendar
import datetime

AXIS_STEP = 100
MAX_DAYS_DAILY = 90
MAX_DAYS_WEEKLY = 730


def active_subscriptions(data, day):
    """Abos, die am Tag laufen, deren Hauptbezüger ihnen angehört und die mindestens einen laufenden Bestandteil haben."""
    return sum(
        subscription.span.includes(day)
        and any(span.includes(day) for span in data.primary_memberships[subscription.id])
        and any(part.span.includes(day) for part in data.parts_by_subscription[subscription.id])
        for subscription in data.subscriptions
    )


def active_shares(data, day):
    return sum(share.span.includes(day) for share in data.shares)


def first_subscription_day(data):
    return min((s.span.start for s in data.subscriptions if s.span.start), default=None)


def first_share_day(data):
    return min((s.span.start for s in data.shares if s.span.start), default=None)


def reporting_days(start, end):
    """Bezeichnung der Auflösung und die Tage, deren Werte der Verlauf zeigt.

    Eine Woche bzw. ein Monat ist durch den letzten Tag vertreten, der im Zeitraum liegt.
    """
    length = (end - start).days + 1
    days = [start + datetime.timedelta(days=i) for i in range(length)]
    if length <= MAX_DAYS_DAILY:
        return 'Tageswerte', days
    if length <= MAX_DAYS_WEEKLY:
        return 'Wochenwerte', [day for day in days if day.weekday() == calendar.SUNDAY or day == end]
    return 'Monatswerte', [
        day for day in days if day.day == calendar.monthrange(day.year, day.month)[1] or day == end
    ]


def value_axis(values):
    """Wertebereich auf volle Hundert, mindestens 100 breit, damit kleine Schwankungen nicht gross wirken."""
    low = min(values) // AXIS_STEP * AXIS_STEP
    high = -(-max(values) // AXIS_STEP) * AXIS_STEP
    return low, max(high, low + AXIS_STEP)
