import datetime

from django import template

register = template.Library()


@register.filter
def years_since(date):
    """Dauer seit `date` bis heute in Jahren, z. B. '4.8'; ohne Datum ein leerer Text.

    Bewusst nicht mit `floatformat`: das schriebe auf Deutsch «4,8», und DataTables würde die
    Spalte dann als Text statt als Zahl sortieren.
    """
    if date is None:
        return ''
    return f'{(datetime.date.today() - date).days / 365.25:.1f}'
