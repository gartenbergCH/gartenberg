## MODIFIED Requirements

### Requirement: Filter für Abos
`GET /api/subscriptions` SHALL die Filter `cancelled_since` (Kündigungsdatum am oder nach dem Datum), `created_since` (Erstellungsdatum am oder nach dem Datum), `not_deactivated_before` (Deaktivierungsdatum leer oder am oder nach dem Datum) und `part_type_name_contains` (mindestens ein Bestandteil, dessen Typname den Text ohne Beachtung der Gross-/Kleinschreibung enthält) unterstützen. Jeder dieser Filter zählt als Filter im Sinne der Filterpflicht.

#### Scenario: Gekündigte Abos
- **GIVEN** ein Abo mit Kündigungsdatum 2026-11-10 und eines mit 2026-10-01 oder ohne Kündigung
- **WHEN** `/api/subscriptions?cancelled_since=2026-11-01` abgerufen wird
- **THEN** enthält die Liste nur das Abo vom 2026-11-10

#### Scenario: Neue Abos
- **GIVEN** ein heute erstelltes und ein früher erstelltes Abo
- **WHEN** `/api/subscriptions?created_since=<heutiges Datum>` abgerufen wird
- **THEN** enthält die Liste nur das heute erstellte Abo

#### Scenario: Noch nicht deaktivierte Abos
- **GIVEN** ein Abo ohne Deaktivierungsdatum, eines mit Deaktivierung am 2026-12-31 und eines mit Deaktivierung am 2026-06-30
- **WHEN** `/api/subscriptions?not_deactivated_before=2026-12-01` abgerufen wird
- **THEN** enthält die Liste die ersten beiden Abos und nicht das dritte

#### Scenario: Probeabos
- **GIVEN** ein Abo mit einem Bestandteil des Typs "Probeabo" und eines nur mit dem Typ "Normal"
- **WHEN** `/api/subscriptions?part_type_name_contains=probe` abgerufen wird
- **THEN** enthält die Liste nur das Abo mit dem Typ "Probeabo"

#### Scenario: Mehrere passende Bestandteile
- **GIVEN** ein Abo mit zwei Bestandteilen, deren Typname "probe" enthält
- **WHEN** `/api/subscriptions?part_type_name_contains=probe` abgerufen wird
- **THEN** erscheint das Abo einmal und `count` ist `1`

#### Scenario: Leerer Typname
- **WHEN** `/api/subscriptions?part_type_name_contains=` abgerufen wird
- **THEN** antwortet die API mit `422`

### Requirement: Filter für Anteilscheine
`GET /api/shares` SHALL die Filter `cancelled_since` (Anteilscheine mit Kündigungsdatum `cancelled_date` am oder nach dem Datum) und `not_paid_back_before` (Anteilscheine, deren Rückzahlungsdatum `payback_date` leer ist oder am oder nach dem Datum liegt) unterstützen. `not_paid_back_before` zählt als Filter im Sinne der Filterpflicht.

#### Scenario: Gekündigte Anteilscheine
- **GIVEN** ein am 2026-11-10 gekündigter, ein früher gekündigter und ein nicht gekündigter Anteilschein
- **WHEN** `/api/shares?cancelled_since=2026-11-01` abgerufen wird
- **THEN** enthält die Liste nur den am 2026-11-10 gekündigten Anteilschein

#### Scenario: Noch nicht zurückbezahlte Anteilscheine
- **GIVEN** ein Anteilschein ohne Rückzahlung, einer mit Rückzahlung am 2026-12-31 und einer mit Rückzahlung am 2026-06-30
- **WHEN** `/api/shares?not_paid_back_before=2026-12-01` abgerufen wird
- **THEN** enthält die Liste die ersten beiden Anteilscheine und nicht den dritten

### Requirement: Filter für Rechnungen
`GET /api/bills` SHALL die Filter `paid` (Boolean), `member_id`, `since` (Rechnungsdatum am oder nach dem Datum), `until` (Rechnungsdatum am oder vor dem Datum) und `published` (Boolean: nur zugestellte beziehungsweise nicht zugestellte Rechnungen) unterstützen. `since` und `until` MUST kombinierbar sein und beide den Stichtag einschliessen.

#### Scenario: Offene Rechnungen
- **GIVEN** eine bezahlte und eine offene Rechnung
- **WHEN** `/api/bills?paid=false` abgerufen wird
- **THEN** enthält die Liste nur die offene Rechnung

#### Scenario: Rechnungen eines Mitglieds seit Datum
- **GIVEN** Rechnungen von zwei Mitgliedern, eine davon vor dem Stichtag
- **WHEN** `/api/bills?member_id=<id>&since=<Stichtag>` abgerufen wird
- **THEN** enthält die Liste nur die Rechnungen dieses Mitglieds ab dem Stichtag

#### Scenario: Rechnungen bis Stichtag
- **GIVEN** Rechnungen vom 2026-10-01, 2026-11-01 und 2026-11-20
- **WHEN** `/api/bills?until=2026-11-01` abgerufen wird
- **THEN** enthält die Liste die Rechnungen vom 2026-10-01 und 2026-11-01

#### Scenario: Zugestellte Rechnungen
- **GIVEN** eine zugestellte und eine nicht zugestellte Rechnung
- **WHEN** `/api/bills?published=true` abgerufen wird
- **THEN** enthält die Liste nur die zugestellte Rechnung

#### Scenario: Mahnkandidaten
- **GIVEN** offene Rechnungen: zugestellt vor 40 Tagen, zugestellt vor 10 Tagen, nicht zugestellt vor 40 Tagen; sowie eine bezahlte zugestellte vor 40 Tagen
- **WHEN** `/api/bills?paid=false&published=true&until=<heute minus 30 Tage>` abgerufen wird
- **THEN** enthält die Liste nur die offene, zugestellte Rechnung von vor 40 Tagen
