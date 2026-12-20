## ADDED Requirements

### Requirement: Paketname der Bestandteile in der Historie
`parts[].type` jedes Abos der Historie SHALL wie bei `GET /api/subscriptions/{id}` das Feld `bundle_name` (Name des Abo-Pakets, `""` ohne Paketname) enthalten.

#### Scenario: Bestandteil mit Paketname
- **GIVEN** ein Abo mit Bestandteil des Typs «Ganz» im Paket «Gemüse Ganz»
- **WHEN** die Historie abgerufen wird
- **THEN** enthält `parts[].type` `bundle_name: "Gemüse Ganz"`
