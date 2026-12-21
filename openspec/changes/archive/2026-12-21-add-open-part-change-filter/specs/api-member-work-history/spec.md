## ADDED Requirements

### Requirement: Id der Bestandteile in der Historie
`parts[]` jedes Abos der Historie SHALL wie bei `GET /api/subscriptions/{id}` das Feld `id` (Id des Bestandteils) enthalten.

#### Scenario: Bestandteil mit Id
- **GIVEN** ein Abo mit einem Bestandteil
- **WHEN** die Historie abgerufen wird
- **THEN** enthält `parts[]` dieselbe `id` wie `GET /api/subscriptions/{id}`
