## ADDED Requirements

### Requirement: Mitgliedschaften am Abo
`GET /api/subscriptions/{id}` und die Einträge von `GET /api/subscriptions` SHALL ein Feld `memberships` liefern: alle tatsächlich erfassten Mitgliedschaften des Abos (Haupt- und Mitbezüger), auch noch nicht beigetretene und beendete. Jeder Eintrag MUST `member` (Objekt mit `id`, `first_name`, `last_name`), `join_date` (`YYYY-MM-DD`, `null` = Beitritt ausstehend) und `leave_date` (`YYYY-MM-DD`, `null` = offen) enthalten. Die API MUST keine Einträge ergänzen und keine Daten ableiten; hat das Abo keine Mitgliedschaft, ist `memberships` eine leere Liste. Die Einträge sind aufsteigend nach `id` sortiert.

#### Scenario: Beitritt ausstehend
- **GIVEN** ein nicht aktiviertes Abo, dessen Hauptbezüger eine Mitgliedschaft ohne Beitrittsdatum hat
- **WHEN** das Abo abgerufen wird
- **THEN** enthält `memberships` einen Eintrag mit diesem Mitglied und `join_date: null`

#### Scenario: Beigetretenes Mitglied
- **GIVEN** ein Abo, dessen Hauptbezüger seit 2027-01-01 beigetreten ist
- **WHEN** das Abo abgerufen wird
- **THEN** trägt der Eintrag `join_date: "2027-01-01"` und `leave_date: null`

#### Scenario: Keine Mitgliedschaft erfunden
- **GIVEN** ein aktiviertes Abo ohne erfasste Mitgliedschaft
- **WHEN** das Abo abgerufen wird
- **THEN** ist `memberships` eine leere Liste

#### Scenario: Liste und Einzelabruf
- **WHEN** dasselbe Abo mit `GET /api/subscriptions/{id}` und in `GET /api/subscriptions?ids=…` abgerufen wird
- **THEN** ist `memberships` identisch

## MODIFIED Requirements

### Requirement: Rechnungen am Abo
`GET /api/subscriptions/{id}` SHALL ein Feld `bills` liefern: **alle** Rechnungen des Hauptbezügers des Abos, auch solche, die nicht dieses Abo betreffen, jeweils mit denselben Feldern wie `GET /api/bills/{id}` (`id`, `date`, `paid`, `amount`, `member_id`, `published`, `notification_sent`, `subscription_ids`, `open_amount`, `member`), aufsteigend nach Datum und Id sortiert. Welche Rechnung dieses Abo betrifft, ist an `subscription_ids` erkennbar. Hat das Abo keinen Hauptbezüger oder dieser keine Rechnungen, MUST `bills` eine leere Liste sein. Die OpenAPI-Beschreibung von `bills` MUST diese Zuordnung ausweisen.

#### Scenario: Offene und bezahlte Rechnung
- **GIVEN** ein Abo, dessen Hauptbezüger eine bezahlte und eine offene, zugestellte Rechnung hat
- **WHEN** das Abo abgerufen wird
- **THEN** enthält `bills` beide Rechnungen mit `id`, `date`, `paid`, `amount`, `published`, `notification_sent`, `subscription_ids`, `open_amount` und `member`

#### Scenario: Rechnungen anderer Mitglieder
- **GIVEN** eine Rechnung eines Mitglieds, das nicht Hauptbezüger des Abos ist
- **WHEN** das Abo abgerufen wird
- **THEN** fehlt diese Rechnung in `bills`

#### Scenario: Rechnung eines anderen Abos desselben Hauptbezügers
- **GIVEN** ein Hauptbezüger mit zwei Abos und einer Rechnung, die nur Bestandteile des zweiten Abos enthält
- **WHEN** das erste Abo abgerufen wird
- **THEN** enthält `bills` diese Rechnung, `subscription_ids` enthält aber nicht die Id des ersten Abos

#### Scenario: Ohne Hauptbezüger
- **GIVEN** ein Abo ohne Hauptbezüger
- **WHEN** es abgerufen wird
- **THEN** ist `bills` eine leere Liste

### Requirement: Soll und Probetage am Bestandteil-Typ
Der Typ eines Bestandteils (`parts[].type`) SHALL zusätzlich `required_assignments` (Soll-Einsätze pro Jahr, Zahl) und `trial_days` (Probetage, `0` ohne Probe) liefern. `trial_days > 0` MUST genau die Probe-Typen bezeichnen (so unterscheidet juntagrico Probe-Bestandteile); die OpenAPI-Beschreibung MUST dies festhalten. Bestehende Felder MUST unverändert bleiben.

#### Scenario: Regulärer und Probe-Typ
- **GIVEN** ein Abo mit Typ «Ganz» (8 Einsätze, keine Probe) und Probe-Typ (2 Einsätze, 30 Probetage)
- **WHEN** das Abo abgerufen wird
- **THEN** tragen die Typen `required_assignments` 8.0 bzw. 2.0 und `trial_days` 0 bzw. 30
