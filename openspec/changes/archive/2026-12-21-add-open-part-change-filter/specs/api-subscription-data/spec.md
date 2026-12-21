## ADDED Requirements

### Requirement: Id des Bestandteils
Jeder Eintrag von `parts` SHALL das Feld `id` enthalten: die Id des Bestandteils. Das Feld ist additiv, bestehende Felder bleiben unverändert; die Reihenfolge der Bestandteile bleibt unverändert.

#### Scenario: Zwei Bestandteile desselben Typs
- **GIVEN** ein Abo mit zwei Bestandteilen desselben Typs
- **WHEN** das Abo abgerufen wird
- **THEN** tragen die beiden Einträge von `parts` verschiedene `id`

#### Scenario: Id bleibt über Abrufe stabil
- **WHEN** dasselbe Abo mit `GET /api/subscriptions/{id}` und in `GET /api/subscriptions?ids=…` abgerufen wird
- **THEN** tragen entsprechende Bestandteile dieselbe `id`
