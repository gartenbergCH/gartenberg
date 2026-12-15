# api-subscription-data Specification

## Purpose

Externe Systeme können die Datumsangaben eines Abos per Id abrufen.

## Requirements

### Requirement: Abo-Daten per Id
`GET /api/subscriptions/{id}` SHALL für ein existierendes Abo ein JSON-Objekt mit `id`, `activation_date` (Aktivierungsdatum), `cancellation_date` (Kündigungsdatum) und `deactivation_date` (Deaktivierungsdatum) liefern. Datumswerte MUST im Format `YYYY-MM-DD` ausgegeben werden, ein nicht gesetztes Datum als `null`.

#### Scenario: Aktives Abo
- **GIVEN** ein aktives Abo mit Aktivierungsdatum, ohne Kündigung
- **WHEN** es mit gültigem Token abgerufen wird
- **THEN** ist `activation_date` gesetzt, `cancellation_date` und `deactivation_date` sind `null`

#### Scenario: Gekündigtes und deaktiviertes Abo
- **GIVEN** ein Abo mit allen drei Daten
- **WHEN** es abgerufen wird
- **THEN** enthält die Antwort `200` alle drei Daten

#### Scenario: Unbekannte Id
- **WHEN** eine nicht existierende Id abgerufen wird
- **THEN** antwortet die API mit `404`
