"""Diagramme der Kennzahlenseiten: Bezeichnungen, Beschreibungen, Einheiten und die Daten für Skript und Tabelle."""
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings

NO_VALUE = '–'
COUNT, PERCENT, FRANCS = 'count', 'percent', 'francs'

SINCE_2022 = 'Einsätze werden erst seit 2022 erfasst; ohne erfasste Einsätze gibt es keinen Wert.'


@dataclass(frozen=True)
class Series:
    label: str
    value: Callable  # YearFigures -> Zahl oder None
    description: str = ''


@dataclass(frozen=True)
class Chart:
    key: str
    title: str
    series: tuple[Series, ...]
    unit: str = COUNT
    description: str = ''  # für alle Linien gemeinsam


def single(key, title, value, description, unit=COUNT):
    return Chart(key, title, (Series(title, value),), unit, description)


def _size(name):
    return lambda figures: figures.basket_sizes[name]


BEFORE_FARM_PRODUCTS = (
    Chart('started', 'Unterjährige neue Abos', (
        Series('Gestartete reguläre Abos', lambda f: f.regular_started,
               'Abos, die im Jahr aktiviert wurden und nicht mit einem Probeabo starten. Ein Wechsel der Korbgrösse '
               'ist kein neuer Start.'),
        Series('Gestartete Probeabos', lambda f: f.trials_started,
               'Abos, die im Jahr aktiviert wurden und mit einem Probeabo starten.'),
    )),
    Chart('changed', 'Aboveränderungen', (
        Series('Gekündigte Abos', lambda f: f.canceled,
               'Abos mit Deaktivierungsdatum im Jahr. Grössenwechsel und Ferienstops zählen nicht.'),
        Series('Aboerhöhungen', lambda f: f.upgrades,
               'Wechsel auf eine grössere Korbgrösse im selben Abo. Der Übertritt vom Probeabo zählt nicht.'),
        Series('Aboreduktionen', lambda f: f.downgrades,
               'Wechsel auf eine kleinere Korbgrösse im selben Abo. Der Übertritt vom Probeabo zählt nicht.'),
    )),
    single('holiday-stops', 'Ferienstops', lambda f: f.holiday_stops,
           'Beim Abo erfasste Absenzen und Unterbrüche von mindestens einem Monat zwischen zwei Bestandteilen. Ein '
           'Ferienstop über den Jahreswechsel zählt in beiden Jahren.'),
    single('trials-extended', 'Verlängerte Probeabos', lambda f: f.trials_extended_percent,
           'Anteil der im Jahr beendeten Probeabos, auf die im selben Abo ein reguläres folgt, auch nach einer Lücke. '
           'Ohne beendetes Probeabo gibt es keinen Wert.', PERCENT),
    single('members', 'Genossenschafter', lambda f: f.cooperative_members,
           'Personen, die am Stichtag mindestens einen bezahlten und nicht beendeten Anteilschein halten. Gezählt '
           'werden Personen, nicht Anteilscheine.'),
    single('active', 'Aktive Abos', lambda f: f.active_subscriptions,
           'Am Stichtag aktive Abos, gezählt wie im Aboverlauf: jedes einmal, auch mit mehreren Bestandteilen.'),
    Chart('sizes', 'Gemüseabos', (
        Series('Ganze Abos', _size('Ganz')),
        Series('Halbe Abos', _size('Halb')),
        Series('Minikörbe', _size('Mini Korb')),
        Series('Ernteanteile', lambda f: f.harvest_shares),
    ), description='Am Stichtag laufende Gemüseabos je Korbgrösse, ohne Probeabos. Ernteanteile fassen sie zusammen: '
                   'ganz = 1, halb = 0.5, mini = 0.25.'),
)

AFTER_FARM_PRODUCTS = (
    single('assignments-saturdays', 'Samstage mit Einsätzen', lambda f: f.saturdays,
           'Samstage, an denen mindestens eine Person für einen nicht abgesagten Einsatz eingeschrieben war. Mehrere '
           f'Einsätze am selben Tag zählen einmal. {SINCE_2022}'),
    single('assignments-on-saturdays', 'Samstagseinsätze', lambda f: f.saturday_assignments,
           'Einschreibungen auf nicht abgesagte Einsätze an Samstagen. Gezählt werden Einschreibungen, nicht deren '
           f'Wert. {SINCE_2022}'),
    single('obligation', 'Abos mit erfüllter Einsatzpflicht', lambda f: f.obligation_met_percent,
           'Anteil der am Stichtag laufenden Abos, die ihr Soll geleistet haben; ein Rest unter 0.5 Einsätzen gilt als '
           f'geleistet. {SINCE_2022}', PERCENT),
)

ASSIGNMENTS = Chart('assignments', 'Arbeitseinsätze', (
    Series('Geleistete Arbeitseinsätze', lambda f: f.assignments_done,
           f'Summe der Werte aller Einschreibungen auf nicht abgesagte Einsätze. {SINCE_2022}'),
    Series('Soll-Arbeitseinsätze', lambda f: f.assignments_required,
           'Benötigte Einsätze aller Abos, die im Jahr liefen, auch der gekündigten: anteilig nach Laufzeit, zuzüglich '
           'Zuschlägen, je Abo gerundet. Absenzen senken das Soll nicht, Nachholeinsätze zählen nicht dazu.'),
    Series('Fehlende Arbeitseinsätze', lambda f: f.assignments_missing,
           'Summe der Einsätze, die den Abos bis zu ihrem Soll fehlen, je Abo gerundet. Mehrleistung eines Abos '
           'gleicht den Rückstand eines anderen nicht aus.'),
))


def _revenue_chart():
    former = '; '.join(
        f'bis und mit {year}: ' + ', '.join(f'{name} {price} CHF' for name, price in prices.items())
        for year, prices in sorted(settings.FORMER_SUBSCRIPTION_PRICES.items()))
    return single(
        'revenue', 'Aboumsatz', lambda f: f.revenue,
        'Näherung aus den Preisen der Gemüseabos und Hofprodukte: je Monat Laufzeit ein Zwölftel des Jahrespreises, '
        'Probeabos mit vollem Preis im Jahr ihres Beginns, zuzüglich Zuschlägen und Rabatten. Ferienstops mindern den '
        'Umsatz nicht. Rückerstattungen und offene Rechnungen sind nicht berücksichtigt. Gerechnet mit den aktuellen '
        f'Preisen{f" ({former})" if former else ""}.', FRANCS)


def _farm_product_charts(years):
    types = sorted({key for figures in years for key in figures.farm_products})
    bundles = dict.fromkeys(bundle for bundle, _ in types)
    return [
        Chart(f'farm-products-{number}', f'Hofprodukte: {bundle}',
              tuple(Series(name, lambda f, key=(bundle, name): f.farm_products[key]) for b, name in types if b == bundle),
              description='Am Stichtag laufende Abos je Sorte. Aufgeführt sind Sorten, die in einem der Jahre bezogen '
                          'wurden.')
        for number, bundle in enumerate(bundles, 1)
    ]


def format_value(value, unit):
    if value is None:
        return NO_VALUE
    if unit == FRANCS:
        return f'{value:,.0f}'.replace(',', '’') + ' CHF'
    text = f'{Decimal(value):f}'
    if '.' in text:
        text = text.rstrip('0').rstrip('.')
    return text + ('%' if unit == PERCENT else '')


def _series_data(label, values, unit, description=''):
    return {
        'label': label,
        'description': description,
        'values': [None if value is None else float(value) for value in values],
        'texts': [format_value(value, unit) for value in values],
    }


def yearly_charts(years, today):
    """Diagramme der Jahreskennzahlen; jedes beginnt mit dem ersten Jahr, in dem eine Linie einen Wert hat."""
    charts = [*BEFORE_FARM_PRODUCTS, *_farm_product_charts(years), _revenue_chart(), ASSIGNMENTS, *AFTER_FARM_PRODUCTS]
    result = []
    for chart in charts:
        first = next((i for i, f in enumerate(years) if any(s.value(f) for s in chart.series)), 0)
        shown = years[first:]
        result.append({
            'id': f'chart-{chart.key}',
            'title': chart.title,
            'description': chart.description,
            'labels': [f.year for f in shown],
            'series': [_series_data(s.label, [s.value(f) for f in shown], chart.unit, s.description) for s in chart.series],
            'axis': {'min': 0, 'max': 100} if chart.unit == PERCENT else {'min': 0},
            'percent': chart.unit == PERCENT,
            'provisional': shown[-1].day == today,
        })
    return result


def history_chart(label, days, values, axis):
    return {
        'id': 'chart-history',
        'title': label,
        'labels': [f'{day:%d.%m.%Y}' for day in days],
        'series': [_series_data(label, values, COUNT)],
        'axis': {'min': axis[0], 'max': axis[1]},
        'percent': False,
        'provisional': False,
    }
