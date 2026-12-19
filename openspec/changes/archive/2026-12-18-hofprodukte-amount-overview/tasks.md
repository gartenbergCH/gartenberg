# Tasks

## 1. Daten der Hofprodukte Mengen Übersicht

- [x] 1.1 In `gartenberg/depot_lists.py` `_hofprodukte_amount_context(context)` umsetzen: Hofprodukte = `SubscriptionProduct.objects.on_depot_list()` ohne `MAIN_PRODUCT_NAME`; je Produkt `_product_depotlist_context(name)(context)` aufrufen und je Grösse aus `sizes.on_depot_list()` die Anzahl mit dem GartenBerg-`parts_by_size(...).served_on(date).count()` bestimmen; `rows` nach normalisiertem `(Produkt, Grösse)` sortieren (casefold, Akzente entfernt); `messages` ohne Duplikate zusammenführen
- [x] 1.2 Tests in `gartenberg/tests/test_depot_lists.py` (neue Klasse, Aufbau wie `DepotListProductSizeTest`): eine Zeile je sichtbarer Hofprodukte-Grösse, kein Gemüse, unsichtbare Grösse fehlt, Grösse ohne Bezug mit 0, Summe über zwei Depots, zwei Bestandteile eines Abos zählen doppelt, bestellte/deaktivierte Bestandteile und Absenz zählen nicht, Anzahl = Total der Mehl-Liste, Sortierung (Produkt, dann Grösse, inkl. Gross-/Kleinschreibung), Hinweis zu nicht zugeordnetem Abo-Typ; `tooling/docker.sh test` ist grün

## 2. Template und Listen-Eintrag

- [x] 2.1 Template `gartenberg/templates/exports/amount_overview_hofprodukte.html` (Hochformat, `snippet_depotlist_style.css`, Kopfzeile "Erstellt am …, Stichtag …", Tabelle mit `<thead>` "Produkt" / "Produktgrösse" / "Anzahl" rechtsbündig, Hinweise) anlegen und in `DEPOT_LISTS` als `'amount_overview_hofprodukte'` mit Name "Hofprodukte Mengen Übersicht" eintragen; Render-Test prüft Spaltentitel, Zeilenreihenfolge im HTML und Stichtag
- [x] 2.2 `test_generate_depot_list_command_creates_all_category_pdfs` um `amount_overview_hofprodukte` erweitern; `tooling/docker.sh test` und `tooling/docker.sh lint` sind grün
- [x] 2.3 Manuelle Sichtprüfung des PDFs: `tooling/docker.sh demo` (bzw. `dump-up` mit Produktionsdaten), Listen erzeugen, PDF öffnen und prüfen, dass die Tabelle auf die Seite passt und mit der Mehl-Liste übereinstimmt

## 3. E2E und Dokumentation

- [x] 3.1 E2E-Test (gemäss `docs/e2e-reference.md`, mit Screenshots): nach dem Erzeugen der Listen ist "Hofprodukte Mengen Übersicht" verlinkt und das PDF enthält die Spaltentitel (pypdf); `tooling/docker.sh e2e` ist grün und bleibt im Rahmen der bisherigen Laufzeit
- [x] 3.2 `docs/e2e-testcases.md` im Abschnitt Depot-Listen um die neue Liste ergänzen

## Workflow follow-up

- Change nach Review archivieren (`/openspec-archive-change`), dabei entsteht `openspec/specs/depot-lists/spec.md`.
