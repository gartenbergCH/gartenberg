# Design

## Context

- Depotlisten werden über `DEPOT_LISTS` (`gartenberg/depot_lists.py`) konfiguriert. juntagrico rendert jeden
  Eintrag mit dem Basis-Kontext aus `juntagrico.util.depot_list.depot_list_data` (`date`, `subscriptions`,
  `products`, `depots`, `tours`, `messages`, …) ergänzt um das Resultat von `extra_context(context)` zu einem PDF
  (`render_to_pdf_storage`). Ein neuer Eintrag erscheint damit automatisch bei `generate_depot_list` und in der
  Listen-Übersicht im Admin-Bereich.
- `_product_depotlist_context(product_name)` liefert pro Produkt die Abos mit am Stichtag aktivem Bestandteil
  (Absenzen ausgenommen) und die Hinweise zu nicht zugeordneten Abo-Typen. Die Mengen je Grösse ergeben sich auf
  den Listen aus `parts_by_size(subscriptions, size)|served_on:date|count` mit dem GartenBerg-Override von
  `parts_by_size` (Zuordnung Abo-Typ → Produktgrösse, `gartenberg/templatetags/gartenberg/depot_extras.py`).
- Die juntagrico-Vorlage `exports/amount_overview.html` ist nach Touren aufgebaut und hat je Grösse eine Spalte;
  mit ~20 Hofprodukte-Grössen passt das nicht auf eine Seite.

## Goals / Non-Goals

**Goals:**
- Anzahl je Grösse exakt mit denselben Regeln wie die Produkt-Listen ermitteln (eine Quelle der Zählregeln).
- Eine schlichte, hochformatige Tabelle, die auch bei weiteren Hofprodukten ohne Codeänderung wächst.

**Non-Goals:**
- Aufschlüsselung nach Tour oder Depot (die Mengen pro Depot stehen auf den Produkt-Listen).
- Gewichtung mit `ProductSize.units`: gezählt werden Bestandteile (= bereitzustellende Einheiten der Grösse),
  analog den Grössen-Spalten der bestehenden Listen.
- Änderungen an der Gemüse-"Mengen Übersicht".

## Decisions

1. **Zeilen in Python vorberechnen statt im Template zählen.** Neue `extra_context`-Funktion
   `_hofprodukte_amount_context(context)` in `depot_lists.py`, die eine fertig sortierte Liste
   `rows = [{'product': …, 'size': …, 'count': …}, …]` und `messages` liefert. Das Template iteriert nur.
   Alternative: Template mit verschachtelten Schleifen über `products`/`sizes` und Filtern — verworfen, weil die
   geforderte Sortierung (Produkt, dann Grösse alphabetisch; juntagrico sortiert Grössen nach `sort_order`) und
   die je Produkt unterschiedliche Abo-Menge im Template nicht sauber abbildbar sind.
2. **Zählregeln wiederverwenden.** Für jedes Hofprodukt wird `_product_depotlist_context(name)(context)`
   aufgerufen; dessen `subscriptions` gehen zusammen mit jeder Grösse aus
   `SubscriptionProduct.sizes.on_depot_list()` in den GartenBerg-`parts_by_size(...).served_on(date).count()`.
   Damit stimmen die Zahlen per Konstruktion mit den Totalen der Produkt-Listen überein.
3. **Hofprodukte = `SubscriptionProduct.objects.on_depot_list()` ohne `MAIN_PRODUCT_NAME`.** Dynamisch statt
   fester Liste (Kartoffeln, Mehl, Glarner Alpkäse), damit neue Hofprodukte automatisch erscheinen.
4. **Sortierschlüssel** `(produktname, grössenname)` normalisiert: `casefold()` und Umlaute/Akzente per
   `unicodedata.normalize('NFKD')` entfernt, damit z. B. "Käse" nicht hinter "Kz" landet. Kein `locale.strxfrm`,
   da die Locale im Container nicht garantiert ist.
5. **Hinweise**: Basis-`messages` (aktive Listenhinweise) plus die Hinweise aller Produkt-Kontexte, ohne
   Duplikate in stabiler Reihenfolge.
6. **Template** `gartenberg/templates/exports/amount_overview_hofprodukte.html`, hochformatig, mit
   `snippet_depotlist_style.css` von juntagrico und gleicher Kopfzeile ("Erstellt am …, Stichtag …") wie
   `amount_overview.html`. Spalten: "Produkt", "Produktgrösse", "Anzahl" (rechtsbündig). Hinweise im
   Seitenfuss wie bei `depotlist_compact.html`.
7. **Eintrag** `'amount_overview_hofprodukte': {'name': 'Hofprodukte Mengen Übersicht', …}` in `DEPOT_LISTS`
   nach den Hofprodukte-Listen; Dateiname `amount_overview_hofprodukte.pdf`.

## Risks / Trade-offs

- [Performance: eine Count-Abfrage je Grösse (~20) plus Produkt-Kontexte] → Vernachlässigbar bei der
  Listenerzeugung (einmal täglich bzw. manuell); keine Optimierung nötig.
- [Viele Zeilen mit Anzahl 0 bei wenig bestellten Grössen] → Bewusst ausgewiesen, damit die Übersicht
  vollständig und von Tag zu Tag gleich aufgebaut ist (siehe Spec "Grösse ohne Bezug").
- [Seitenumbruch bei vielen Grössen] → Zeilen sind einzeilig; ~20–30 Zeilen passen auf eine A4-Seite. Bei
  längerer Liste bricht xhtml2pdf die Tabelle um; Kopfzeile der Tabelle per `<thead>` wiederholen.

## Migration Plan

Keine Datenmigration. Nach dem Deployment erscheint die Liste bei der nächsten Listenerzeugung. Rollback durch
Entfernen des `DEPOT_LISTS`-Eintrags.
