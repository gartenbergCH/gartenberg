# Proposal

## Why

Das Dashboard (Prozess-Abgleich, Use Case UC-020) kann Kündigungsprozesse über die API bereits live abgleichen. Für Probeabo- und Mahnungsprozesse fehlen Daten und Filter: Es lässt sich nicht erkennen, ob eine Rechnung zugestellt (`published`) und wie viel noch offen ist, die Registrierung eines Probeabos (Erfassungsdatum, Startdatum, Depot, Adresse) ist nicht abrufbar, und die Umwandlung eines Probeabos lässt sich nicht an der Abo-Kategorie erkennen. Ausserdem muss das Dashboard heute breit laden und selbst filtern (12-Monats-Rückblick bei Kündigungen, alle neuen Abos bei Probeabos).

## What Changes

Alles bleibt schreibgeschützt und rückwärtskompatibel (nur neue Felder und neue optionale Filter).

- **Rechnung** (`BillOut`, auch in `SubscriptionOut.bills`): neue Felder `published` (zugestellt), `open_amount` (Rechnungsbetrag abzüglich Zahlungen) und `member` (Name und E-Mail der Rechnungsperson); `amount` und `member_id` bleiben.
- **Rechnungsfilter** `GET /api/bills`: `published` (Boolean) und `until` (Rechnungsdatum am oder vor dem Datum, Gegenstück zu `since`). Mahnkandidaten: `/api/bills?paid=false&published=true&until=<heute-30>`.
- **Abo** (`SubscriptionOut`): neue Felder `creation_date`, `start_date`, `depot` (`{id, name}`); `primary_member` zusätzlich mit `addr_street`, `addr_zipcode`, `addr_location`, `notes`. `ShareOut.member` bleibt schlank.
- **Bestandteil-Typ** (`PartTypeOut`): neues Feld `category` (Name der Abo-Kategorie).
- **Abo-Filter** `GET /api/subscriptions`: `not_deactivated_before` (Deaktivierungsdatum leer oder am/nach dem Datum) und `part_type_name_contains` (mindestens ein Bestandteil, dessen Typname den Text enthält, ohne Beachtung der Gross-/Kleinschreibung).
- **Anteilschein-Filter** `GET /api/shares`: `not_paid_back_before` (Rückzahlungsdatum leer oder am/nach dem Datum).
- Die neuen Filter zählen als Filter im Sinne der Filterpflicht (ein Aufruf nur damit ist gültig).

Nicht Teil: schreibende Endpunkte, weitere Felder bei `ShareOut` oder beim Kündigungsdatum der Abos (reichen für Kündigungsprozesse aus).

## Capabilities

### New Capabilities
<!-- keine -->

### Modified Capabilities
- `api-bill-data`: neue Felder `published`, `open_amount`, `member`.
- `api-subscription-data`: neue Registrierungsfelder, erweiterter Hauptbezüger, `category` am Bestandteil-Typ, erweiterte Rechnungen am Abo.
- `api-list-queries`: neue Filter `published`, `until` (Rechnungen), `not_deactivated_before`, `part_type_name_contains` (Abos), `not_paid_back_before` (Anteilscheine).

## Impact

- Code: `gartenberg/api.py` (Schemas, Filter, Prefetches), `gartenberg/tests/test_api.py`, README (Felder, Filter, Mahn-Beispiel).
- API: rückwärtskompatibel; das OpenAPI-Dokument wächst automatisch.
- Datenschutz: Adresse und Bemerkungen des Hauptbezügers sowie Name/E-Mail an Rechnungen werden neu über das bestehende Bearer-Token ausgeliefert (Zugriffsprotokoll und `no-store` bestehen bereits).
- Keine neuen Abhängigkeiten, keine Migrationen.
