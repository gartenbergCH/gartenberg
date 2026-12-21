## ADDED Requirements

### Requirement: Filter für noch nicht aktivierte Abos
`GET /api/subscriptions` SHALL den optionalen Filter `not_activated` unterstützen. Bei `true` MUST die Liste genau die Abos enthalten, deren `activation_date`, `cancellation_date` und `deactivation_date` alle leer sind, unabhängig vom Erfassungsdatum. `not_activated=false` MUST mit `422` abgelehnt werden. Der Filter zählt als Filter im Sinne der Filterpflicht, ist mit allen übrigen Filtern und `ids` UND-kombinierbar, und die Antwort enthält wie immer alle `parts`, `primary_member`, `depot` und `memberships`.

#### Scenario: Nicht aktiviertes Abo
- **GIVEN** ein Abo ohne alle drei Daten, ein aktiviertes Abo, ein gekündigtes nicht aktiviertes Abo und ein deaktiviertes Abo
- **WHEN** `/api/subscriptions?not_activated=true` abgerufen wird
- **THEN** enthält die Liste nur das Abo ohne alle drei Daten

#### Scenario: Altes nicht aktiviertes Abo
- **GIVEN** ein vor einem Jahr erfasstes, nicht aktiviertes Abo
- **WHEN** `/api/subscriptions?not_activated=true` abgerufen wird
- **THEN** enthält die Liste das Abo

#### Scenario: Kombination mit ids
- **GIVEN** zwei nicht aktivierte Abos
- **WHEN** `/api/subscriptions?not_activated=true&ids=<Id des ersten>` abgerufen wird
- **THEN** enthält die Liste nur das erste Abo

#### Scenario: Ungültiger Wert
- **WHEN** `/api/subscriptions?not_activated=false` abgerufen wird
- **THEN** antwortet die API mit `422`
