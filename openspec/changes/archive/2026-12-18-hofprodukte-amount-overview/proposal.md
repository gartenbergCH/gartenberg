# Proposal

## Why

Für das Gemüse gibt es bei den Depotlisten eine "Mengen Übersicht", aus der hervorgeht, wie viele Einheiten je
Grösse bereitzustellen sind. Für die Hofprodukte (Kartoffeln, Mehl, Glarner Alpkäse) gibt es nur die Listen pro
Depot und Abo; die Gesamtmenge je Produktgrösse (z. B. wie viele "Weizen HW 1kg") muss heute von Hand aus diesen
Listen zusammengezählt werden.

## What Changes

- Neue Depotliste "Hofprodukte Mengen Übersicht" (PDF), die zusammen mit den übrigen Depotlisten erzeugt wird
  (`generate_depot_list`, Button "Depotlisten erzeugen") und in der Liste der Depotlisten erscheint.
- Inhalt: eine Tabelle mit drei Spalten — Produkt (z. B. "Mehl"), Produktgrösse (z. B. "Weizen HW 1kg") und
  Anzahl am Stichtag bereitzustellender Einheiten, über alle Depots und Touren zusammengezählt.
- Sortierung alphabetisch aufsteigend nach Produkt, bei gleichem Produkt nach Produktgrösse.
- Gezählt wird nach denselben Regeln wie auf den bestehenden Hofprodukte-Listen (aktive Bestandteile am
  Stichtag, Absenzen ausgenommen, Zuordnung Abo-Typ → Produktgrösse); Hinweise zu nicht zugeordneten Abo-Typen
  erscheinen auch hier.
- Die bestehende "Mengen Übersicht" (nur Gemüse) und die übrigen Listen bleiben unverändert.

## Capabilities

### New Capabilities
- `depot-lists`: Depotlisten-PDFs von GartenBerg, die über die juntagrico-Standardlisten hinausgehen; zunächst die
  Hofprodukte Mengen Übersicht.

### Modified Capabilities
<!-- keine -->

## Impact

- `gartenberg/depot_lists.py`: neuer Eintrag in `DEPOT_LISTS` mit eigener `extra_context`-Funktion.
- Neues Template `gartenberg/templates/exports/amount_overview_hofprodukte.html`.
- Tests in `gartenberg/tests/test_depot_lists.py`; ggf. E2E-Abdeckung und `docs/e2e-testcases.md`.
- Keine Migration, keine neuen Abhängigkeiten, keine Änderung an juntagrico-Paketen.
