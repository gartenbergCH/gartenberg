# Spec Delta

## ADDED Requirements

### Requirement: Ausgeliehen-Flag am Anteilschein
`GET /api/shares/{id}` und `GET /api/shares` SHALL zusätzlich `borrowed` als Boolean liefern: `true`, wenn der Anteilschein als ausgeliehen erfasst ist, sonst `false`. Das Feld MUST nie `null` sein und in der OpenAPI-Spezifikation als nicht nullbares Pflichtfeld mit Beschreibung stehen. Bestehende Felder MUST unverändert bleiben.

#### Scenario: Ausgeliehener Anteilschein
- **GIVEN** ein als ausgeliehen erfasster Anteilschein
- **WHEN** er einzeln und über die Liste abgerufen wird
- **THEN** ist `borrowed` beide Male `true`

#### Scenario: Flag nie erfasst
- **GIVEN** ein Anteilschein, für den das Flag nie erfasst wurde
- **WHEN** er einzeln und über die Liste abgerufen wird
- **THEN** ist `borrowed` beide Male `false`

#### Scenario: Flag wieder entfernt
- **GIVEN** ein Anteilschein, dessen Flag gesetzt und wieder entfernt wurde
- **WHEN** er abgerufen wird
- **THEN** ist `borrowed` `false`

#### Scenario: Spezifikation
- **WHEN** `/api/openapi.json` abgerufen wird
- **THEN** ist `borrowed` am Anteilschein ein Pflichtfeld vom Typ `boolean`, nicht nullbar und mit Beschreibung
