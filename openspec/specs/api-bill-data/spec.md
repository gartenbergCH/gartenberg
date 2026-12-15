# api-bill-data Specification

## Purpose

Externe Systeme können Bezahlstatus und Betrag einer Rechnung per Id abrufen.

## Requirements

### Requirement: Rechnungs-Daten per Id
`GET /api/bills/{id}` SHALL für eine existierende Rechnung ein JSON-Objekt mit `id`, `paid` (Boolean, bezahlt ja/nein) und `amount` (Rechnungsbetrag als Zahl) liefern.

#### Scenario: Bezahlte Rechnung
- **GIVEN** eine als bezahlt markierte Rechnung über 120.50
- **WHEN** sie mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `paid: true` und `amount: 120.5`

#### Scenario: Offene Rechnung
- **GIVEN** eine nicht bezahlte Rechnung
- **WHEN** sie abgerufen wird
- **THEN** ist `paid` `false`

#### Scenario: Unbekannte Id
- **WHEN** eine nicht existierende Id abgerufen wird
- **THEN** antwortet die API mit `404`

### Requirement: Rechnungsdatum und Mitglied
`GET /api/bills/{id}` SHALL zusätzlich `date` (Rechnungsdatum, `YYYY-MM-DD`) und `member_id` (Id des Mitglieds, dem die Rechnung gehört) liefern.

#### Scenario: Rechnung mit Datum
- **GIVEN** eine Rechnung vom 2026-11-02 eines Mitglieds
- **WHEN** sie mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `date: "2026-11-02"` und die `member_id` dieses Mitglieds
