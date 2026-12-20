## ADDED Requirements

### Requirement: Filter für Abos nach Paketname
`GET /api/subscriptions` SHALL den optionalen Filter `part_bundle_name_contains` unterstützen: mindestens ein Bestandteil, dessen Typ zu einem Paket gehört, dessen Name den Text ohne Beachtung der Gross-/Kleinschreibung enthält. Er zählt als Filter im Sinne der Filterpflicht und wird mit den übrigen Filtern mit UND verknüpft. Ein leerer Wert MUST mit `422` abgelehnt werden.

#### Scenario: Nachholeinsatz eines Mitglieds
- **GIVEN** ein Mitglied mit einem Abo, dessen Bestandteil den Typ «1 Einsatz» im Paket «Einsatz nachholen» hat, und ein weiteres Abo ohne dieses Paket
- **WHEN** `/api/subscriptions?member_id=<Mitglied>&part_bundle_name_contains=Einsatz nachholen` abgerufen wird
- **THEN** enthält die Liste nur das Abo mit dem Paket «Einsatz nachholen»

#### Scenario: Gross-/Kleinschreibung und Teilstring
- **WHEN** `/api/subscriptions?part_bundle_name_contains=nachhol` abgerufen wird
- **THEN** enthält die Liste dasselbe Abo wie mit `Einsatz nachholen`

#### Scenario: Mehrere passende Bestandteile
- **GIVEN** ein Abo mit zwei Bestandteilen im Paket «Einsatz nachholen»
- **WHEN** `/api/subscriptions?part_bundle_name_contains=nachholen` abgerufen wird
- **THEN** erscheint das Abo einmal und `count` ist `1`

#### Scenario: Typname-Filter bleibt auf den Typnamen beschränkt
- **GIVEN** ein Bestandteil des Typs «1 Einsatz» im Paket «Einsatz nachholen»
- **WHEN** `/api/subscriptions?part_type_name_contains=nachhol` abgerufen wird
- **THEN** ist die Liste leer

#### Scenario: Leerer Paketname
- **WHEN** `/api/subscriptions?part_bundle_name_contains=` abgerufen wird
- **THEN** antwortet die API mit `422`
