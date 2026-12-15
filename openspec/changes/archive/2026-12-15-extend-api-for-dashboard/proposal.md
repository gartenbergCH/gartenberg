# Proposal

## Why

Das Dashboard will Prozessschritte (Probeabo, Abo-Kündigung, Anteilschein-Kündigung, Mahnung) per «Live prüfen» sofort erkennen, statt die nächtliche Synchronisation abzuwarten. Die heutige API (`/api/shares|subscriptions|bills/{id}`) deckt nur einen Teil der Schritte ab; es fehlen Rechnungen und Bestandteile am Abo, Basisdaten sowie Listen- und Batch-Abfragen (siehe `API-WUENSCHE.md`).

## What Changes

- **Abo** (`GET /api/subscriptions/{id}`) zusätzlich: `end_date`, `notes`, `primary_member` (`id`, `first_name`, `last_name`, `email`), `parts` (Bestandteile mit Typ-Id und -Name sowie Aktivierungs-, Kündigungs- und Deaktivierungsdatum) und `bills` (Rechnungen des Hauptbezügers mit `id`, `date`, `paid`, `amount`).
- **Anteilschein** (`GET /api/shares/{id}`) zusätzlich: `notes` und haltendes Mitglied `member` (`id`, `first_name`, `last_name`, `email`).
- **Rechnung** (`GET /api/bills/{id}`) zusätzlich: `date` (Rechnungsdatum) und `member_id`.
- **Listen mit Filtern**: `GET /api/subscriptions?cancelled_since=` / `?created_since=`, `GET /api/shares?cancelled_since=`, `GET /api/bills?paid=false`, ferner `?member_id=` und `?since=` für Rechnungen.
- **Batch-Abruf**: `?ids=1,2,3` an den drei Sammel-Endpunkten.
- **Paginierung**: Sammel-Endpunkte antworten mit `{items, count}` (`limit` Standard 100, max. 500, `offset`); `count` macht unvollständige Antworten erkennbar.
- Die Listenelemente tragen dieselben Felder wie die Einzel-Endpunkte; 404 bei unbekannter Id bleibt unverändert.
- Bisher gab die API bewusst keine Namen oder Mitgliederbezüge heraus; mit `first_name`, `last_name`, `email` werden nun personenbezogene Daten über das bestehende Bearer-Token ausgeliefert (siehe Design).

## Capabilities

### New Capabilities
- `api-list-queries`: Sammel-Endpunkte für Abos, Anteilscheine und Rechnungen mit Filtern (`cancelled_since`, `created_since`, `paid`, `member_id`, `since`) und Batch-Abruf per `ids`.

### Modified Capabilities
- `api-subscription-data`: zusätzliche Felder `end_date`, `notes`, `primary_member`, `parts`, `bills`.
- `api-share-data`: zusätzliche Felder `notes` und `member`.
- `api-bill-data`: zusätzliche Felder `date` und `member_id`.

## Impact

- Code: `gartenberg/api.py` (Schemas, neue Endpunkte, Query-Optimierung mit `select_related`/`prefetch_related`), `gartenberg/tests/test_api.py`, README (Endpunktliste, Beispiele).
- API: rückwärtskompatibel (nur zusätzliche Felder und neue Pfade); OpenAPI-Dokument wird automatisch erweitert.
- Datenschutz: Namen und E-Mail-Adressen sind neu über die API abrufbar; Zugriff weiterhin nur mit Token, Zugriffsprotokoll und `no-store` bestehen bereits.
- Keine neuen Abhängigkeiten, keine Migrationen.
- Out of scope: schreibende Endpunkte, Sortierung nach anderen Feldern, Volltextsuche, weitere Tokens oder Rollen.
