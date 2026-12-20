# Spec Delta

## ADDED Requirements

### Requirement: Filter für Abos eines Mitglieds
`GET /api/subscriptions` SHALL den Filter `member_id` unterstützen: Abos, in denen das Mitglied Hauptbezüger ist oder eine Mitgliedschaft hat, auch beendete und noch nicht aktivierte. Jedes Abo MUST einmal erscheinen. Der Filter zählt als Filter im Sinne der Filterpflicht und lässt sich mit den anderen Filtern kombinieren.

#### Scenario: Abos eines Mitglieds
- **GIVEN** ein Mitglied als Hauptbezüger eines Abos und als Mitbezüger eines zweiten, dazu ein Abo ohne das Mitglied
- **WHEN** `/api/subscriptions?member_id=<Id>` abgerufen wird
- **THEN** enthält die Liste genau die ersten beiden Abos, jedes einmal

#### Scenario: Einsatz nachholen eines Mitglieds
- **GIVEN** ein Mitglied mit einem Abo mit Bestandteil «Einsatz nachholen» und einem Abo ohne
- **WHEN** `/api/subscriptions?member_id=<Id>&part_type_name_contains=einsatz nachholen` abgerufen wird
- **THEN** enthält die Liste nur das Abo mit dem Bestandteil

#### Scenario: Ungültige Mitglieds-Id
- **WHEN** `/api/subscriptions?member_id=abc` abgerufen wird
- **THEN** antwortet die API mit `422`
