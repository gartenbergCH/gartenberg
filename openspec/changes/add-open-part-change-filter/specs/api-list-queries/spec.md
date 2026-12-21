## ADDED Requirements

### Requirement: Filter für Abos mit offener Änderung der Bestandteile
`GET /api/subscriptions` SHALL den optionalen Filter `open_part_change` unterstützen. Bei `true` MUST die Liste genau die Abos enthalten, die kein `cancellation_date` tragen, mindestens einen Bestandteil mit `cancellation_date` und leerem `deactivation_date` haben und mindestens einen Bestandteil mit leerem `activation_date`, `cancellation_date` und `deactivation_date`.

#### Scenario: Offene Änderung
- **GIVEN** ein Abo ohne Kündigung mit einem gekündigten, nicht deaktivierten Bestandteil und einem Bestandteil ohne alle drei Daten
- **WHEN** `/api/subscriptions?open_part_change=true` abgerufen wird
- **THEN** enthält die Liste das Abo mit allen seinen Bestandteilen, auch den bereits deaktivierten

#### Scenario: Nur wegfallender Bestandteil
- **GIVEN** ein Abo mit einem gekündigten, nicht deaktivierten Bestandteil, aber ohne neuen Bestandteil
- **WHEN** `/api/subscriptions?open_part_change=true` abgerufen wird
- **THEN** fehlt das Abo in der Liste

#### Scenario: Nur neuer Bestandteil
- **GIVEN** ein Abo mit einem Bestandteil ohne alle drei Daten, aber ohne gekündigten, nicht deaktivierten Bestandteil
- **WHEN** `/api/subscriptions?open_part_change=true` abgerufen wird
- **THEN** fehlt das Abo in der Liste

#### Scenario: Bereits deaktivierter gekündigter Bestandteil
- **GIVEN** ein Abo, dessen gekündigter Bestandteil ein `deactivation_date` trägt, und das einen neuen Bestandteil hat
- **WHEN** `/api/subscriptions?open_part_change=true` abgerufen wird
- **THEN** fehlt das Abo in der Liste

#### Scenario: Bestandteil mit Aktivierung zählt nicht als neu
- **GIVEN** ein Abo mit gekündigtem, nicht deaktiviertem Bestandteil und einem weiteren Bestandteil, dessen `activation_date` gesetzt ist (auch in der Zukunft), ohne Kündigung und Deaktivierung
- **WHEN** `/api/subscriptions?open_part_change=true` abgerufen wird
- **THEN** fehlt das Abo in der Liste

#### Scenario: Gekündigtes Abo
- **GIVEN** ein Abo mit `cancellation_date`, das sonst die Bedingungen erfüllt
- **WHEN** `/api/subscriptions?open_part_change=true` abgerufen wird
- **THEN** fehlt das Abo in der Liste

### Requirement: Verknüpfung und Wert des Filters offene Änderung
`open_part_change` SHALL als Filter im Sinne der Filterpflicht zählen und mit den übrigen Filtern und `ids` mit UND verknüpft werden; jedes Abo erscheint einmal mit allen seinen `parts`. Der Wert `false` MUST mit `422` abgelehnt werden.

#### Scenario: Kombination mit ids und not_deactivated_before
- **GIVEN** zwei Abos mit offener Änderung, nur eines davon mit Deaktivierungsdatum vor dem Stichtag
- **WHEN** `/api/subscriptions?open_part_change=true&ids=<beide>&not_deactivated_before=<Stichtag>` abgerufen wird
- **THEN** enthält die Liste nur das Abo ohne frühere Deaktivierung und `count` ist `1`

#### Scenario: Mehrere passende Bestandteile
- **GIVEN** ein Abo mit zwei wegfallenden und zwei neuen Bestandteilen
- **WHEN** `/api/subscriptions?open_part_change=true` abgerufen wird
- **THEN** erscheint das Abo einmal und `count` ist `1`

#### Scenario: Wert false
- **WHEN** `/api/subscriptions?open_part_change=false` abgerufen wird
- **THEN** antwortet die API mit `422`
