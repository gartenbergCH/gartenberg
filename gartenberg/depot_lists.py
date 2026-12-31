import unicodedata

from django.db.models.functions import Lower

from juntagrico import defaults

# Produkt der Haupt-, Depot- und Mengenübersicht
MAIN_PRODUCT_NAME = 'Gemüse'


def _product_depotlist_context(product_name):
    """Builds an extra_context function that restricts a depotlist.html export to one product."""
    def extra_context(context):
        from juntagrico.entity.subs import Subscription, SubscriptionAbsence, SubscriptionPart
        from juntagrico.entity.subtypes import SubscriptionProduct

        from gartenberg.templatetags.gartenberg.depot_extras import ambiguous_types

        products = SubscriptionProduct.objects.filter(name=product_name).on_depot_list()
        # Massgebend ist, ob der Bestandteil des Produkts am Stichtag aktiv ist, nicht das Abo:
        # sonst erscheinen Abos mit nur bestelltem oder bereits deaktiviertem Bestandteil
        # (z.B. ein aktives Gemüse-Abo mit wartendem Mehl) als leere Zeile.
        # Gekündigte, aber noch nicht deaktivierte Bestandteile bleiben aktiv und erscheinen.
        active_parts = SubscriptionPart.objects.filter(
            type__bundle__product_sizes__product__name=product_name,
            type__bundle__product_sizes__show_on_depot_list=True,
        ).served_on(context['date']).exclude(
            # Abo-Unterbruch (Absenz, z.B. Ferienstopp) am Stichtag: Abo erscheint nicht.
            # SubscriptionPart.served_on() kennt Absenzen nicht. Subscription.served_on() (und damit der Basis-Kontext
            # von juntagrico) schliesst das Abo auch aus, wenn eine Absenz vor und eine andere nach dem Stichtag
            # liegt. Deshalb hier selbst, mit der Absenz als Ganzes.
            subscription__in=SubscriptionAbsence.objects.filter(
                start_date__lte=context['date'], end_date__gte=context['date'],
            ).values('subscription_id'),
        )
        subscriptions = Subscription.objects.filter(
            id__in=active_parts.values('subscription_id'),
        ).order_by(
            # Subscription hat keine Meta.ordering; ohne dieses order_by kämen die Zeilen in
            # beliebiger DB-Reihenfolge. Gleiche Sortierung wie juntagrico.util.depot_list,
            # dessen Basis-Kontext hier überschrieben wird.
            'identifier', Lower('primary_member__first_name'), Lower('primary_member__last_name'),
        ).distinct()
        messages = list(context.get('messages', [])) + [
            f'Abo-Typ "{sub_type}" hat keine Produktgrösse auf Depotliste zugeordnet und wird nicht gezählt.'
            for sub_type in ambiguous_types(product_name).filter(subscription_parts__in=active_parts).distinct()
        ]
        return {'products': products, 'subscriptions': subscriptions, 'messages': messages}
    return extra_context


def _sort_key(text):
    """Alphabetischer Sortierschlüssel ohne Gross-/Kleinschreibung; Umlaute zählen wie der Grundbuchstabe."""
    decomposed = unicodedata.normalize('NFKD', text.casefold())
    return ''.join(char for char in decomposed if not unicodedata.combining(char))


def _hofprodukte_amount_context(context):
    """Hofprodukte Mengen Übersicht: Anzahl je Produktgrösse aller Hofprodukte (alle ausser dem Hauptprodukt).

    Gezählt wird je Produkt mit denselben Abos und Regeln wie auf dessen Depotliste, damit die Zahlen
    mit den Totalen der Kartoffeln-, Mehl- und Alpkäse-Liste übereinstimmen.
    """
    from juntagrico.entity.subtypes import SubscriptionProduct

    from gartenberg.templatetags.gartenberg.depot_extras import parts_by_size

    rows = []
    messages = list(context.get('messages', []))
    for product in SubscriptionProduct.objects.on_depot_list().exclude(name=MAIN_PRODUCT_NAME):
        product_context = _product_depotlist_context(product.name)(context)
        for message in product_context['messages']:
            if message not in messages:
                messages.append(message)
        for size in product.sizes.on_depot_list():
            rows.append({
                'product': product.name,
                'size': size.name,
                'count': parts_by_size(product_context['subscriptions'], size).served_on(context['date']).count(),
            })
    rows.sort(key=lambda row: (_sort_key(row['product']), _sort_key(row['size'])))
    return {'rows': rows, 'messages': messages}


DEPOT_LISTS = defaults.DEPOT_LISTS | {
    # Weiterhin nur Gemüse, damit die Haupt-, Depot- und Mengenübersicht nicht durch
    # die Hofprodukte-Kategorien unübersichtlich werden.
    'depotlist': {
        'template': 'exports/depotlist.html',
        'extra_context': _product_depotlist_context(MAIN_PRODUCT_NAME),
    },
    'depot_overview': {
        'template': 'exports/depot_overview.html',
        'extra_context': _product_depotlist_context(MAIN_PRODUCT_NAME),
    },
    'amount_overview': {
        'template': 'exports/amount_overview.html',
        'extra_context': _product_depotlist_context(MAIN_PRODUCT_NAME),
    },
    'depotlist_kartoffeln': {
        'name': 'Kartoffeln-Liste',
        'template': 'exports/depotlist.html',
        'extra_context': _product_depotlist_context('Kartoffeln'),
    },
    'depotlist_mehl': {
        'name': 'Mehl-Liste',
        # Mehl (10 Produktgrössen) und Glarner Alpkäse (8) sprengen die Portrait-Tabelle;
        # Querformat ohne "abgeholt"/"Tasche retour"-Spalten passt auf die Seite
        # (siehe gartenberg/templates/exports/depotlist_compact.html).
        'template': 'exports/depotlist_compact.html',
        'extra_context': _product_depotlist_context('Mehl'),
    },
    'depotlist_alpkaese': {
        'name': 'Glarner Alpkäse-Liste',
        'template': 'exports/depotlist_compact.html',
        'extra_context': _product_depotlist_context('Glarner Alpkäse'),
    },
    'amount_overview_hofprodukte': {
        'name': 'Hofprodukte Mengen Übersicht',
        # Hochformatige Tabelle (Produkt, Produktgrösse, Anzahl) statt einer Spalte je Grösse wie in
        # exports/amount_overview.html; die rund 20 Hofprodukte-Grössen passen sonst nicht auf die Seite.
        'template': 'exports/amount_overview_hofprodukte.html',
        'extra_context': _hofprodukte_amount_context,
    },
}
