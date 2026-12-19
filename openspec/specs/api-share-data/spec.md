# api-share-data Specification

## Purpose

Externe Systeme können die Datumsangaben eines Anteilscheins per Id abrufen.

## Requirements

### Requirement: Anteilschein-Daten per Id
`GET /api/shares/{id}` SHALL für einen existierenden Anteilschein ein JSON-Objekt mit `id`, `paid_date` (Bezahlt am), `cancelled_date` (Gekündigt am), `termination_date` (Gekündigt auf) und `payback_date` (Zurückbezahlt am) liefern. Datumswerte MUST im Format `YYYY-MM-DD` ausgegeben werden, ein nicht gesetztes Datum als `null`.

#### Scenario: Anteilschein mit allen Daten
- **GIVEN** ein Anteilschein mit allen vier Daten gesetzt
- **WHEN** er mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` die vier Daten als `YYYY-MM-DD`

#### Scenario: Anteilschein ohne Kündigung
- **GIVEN** ein bezahlter, nicht gekündigter Anteilschein
- **WHEN** er abgerufen wird
- **THEN** sind `cancelled_date`, `termination_date` und `payback_date` `null`

#### Scenario: Unbekannte Id
- **WHEN** eine nicht existierende Id abgerufen wird
- **THEN** antwortet die API mit `404`

### Requirement: Basisdaten des Anteilscheins
`GET /api/shares/{id}` SHALL zusätzlich `notes` (Notizen, leer als `""`) und `member` (haltendes Mitglied) liefern. `member` MUST ein Objekt mit `id`, `first_name`, `last_name` und `email` sein.

#### Scenario: Anteilschein mit Notiz
- **GIVEN** ein Anteilschein mit Notiz, gehalten von einem Mitglied
- **WHEN** er mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `notes` und `member` mit `id`, `first_name`, `last_name`, `email`

#### Scenario: Anteilschein ohne Notiz
- **GIVEN** ein Anteilschein ohne Notiz
- **WHEN** er abgerufen wird
- **THEN** ist `notes` `""`

### Requirement: Wert des Anteilscheins
`GET /api/shares/{id}` und `GET /api/shares` SHALL zusätzlich `value` liefern: den Wert des Anteilscheins in CHF als Dezimalzahl in einem String mit zwei Nachkommastellen (z.B. `"250.00"`). Bestehende Felder, darunter `paid_date`, MUST unverändert bleiben.

#### Scenario: Anteilschein mit Wert
- **GIVEN** ein Anteilschein mit Wert 250 CHF
- **WHEN** er mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `value: "250.00"` und weiterhin `paid_date`

#### Scenario: Wert in der Liste
- **GIVEN** zwei Anteilscheine mit Wert 250 und 100.50 CHF
- **WHEN** `GET /api/shares?ids=…` abgerufen wird
- **THEN** tragen die Elemente von `items` `value` `"250.00"` bzw. `"100.50"`
