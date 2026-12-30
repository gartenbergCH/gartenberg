# api-subscription-data Specification

## Purpose

Externe Systeme können die Datumsangaben eines Abos per Id abrufen.

## Requirements

### Requirement: Abo-Daten per Id
`GET /api/subscriptions/{id}` SHALL für ein existierendes Abo ein JSON-Objekt mit `id`, `activation_date` (Aktivierungsdatum), `cancellation_date` (Kündigungsdatum) und `deactivation_date` (Deaktivierungsdatum) liefern. Datumswerte MUST im Format `YYYY-MM-DD` ausgegeben werden, ein nicht gesetztes Datum als `null`.

#### Scenario: Aktives Abo
- **GIVEN** ein aktives Abo mit Aktivierungsdatum, ohne Kündigung
- **WHEN** es mit gültigem Token abgerufen wird
- **THEN** ist `activation_date` gesetzt, `cancellation_date` und `deactivation_date` sind `null`

#### Scenario: Gekündigtes und deaktiviertes Abo
- **GIVEN** ein Abo mit allen drei Daten
- **WHEN** es abgerufen wird
- **THEN** enthält die Antwort `200` alle drei Daten

#### Scenario: Unbekannte Id
- **WHEN** eine nicht existierende Id abgerufen wird
- **THEN** antwortet die API mit `404`

### Requirement: Basisdaten des Abos
`GET /api/subscriptions/{id}` SHALL zusätzlich `end_date` (Enddatum), `notes` (Notizen, Text, leer als `""`) und `primary_member` (Hauptbezüger) liefern. `primary_member` MUST ein Objekt mit `id`, `first_name`, `last_name`, `email`, `addr_street`, `addr_zipcode`, `addr_location` und `notes` (Bemerkungen zum Mitglied, leer als `""`) sein oder `null`, wenn das Abo keinen Hauptbezüger hat. `end_date` MUST als `YYYY-MM-DD` oder `null` ausgegeben werden.

#### Scenario: Abo mit Hauptbezüger
- **GIVEN** ein Abo mit Hauptbezüger, Enddatum und Notiz; das Mitglied hat Adresse und Bemerkung
- **WHEN** es mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `end_date`, `notes` und `primary_member` mit `id`, `first_name`, `last_name`, `email`, `addr_street`, `addr_zipcode`, `addr_location` und `notes`

#### Scenario: Abo ohne Hauptbezüger und Enddatum
- **GIVEN** ein Abo ohne Hauptbezüger, ohne Enddatum und ohne Notiz
- **WHEN** es abgerufen wird
- **THEN** sind `primary_member` und `end_date` `null` und `notes` ist `""`

### Requirement: Bestandteile des Abos
`GET /api/subscriptions/{id}` SHALL ein Feld `parts` liefern: eine Liste aller Bestandteile des Abos. Jeder Eintrag MUST `type` (Objekt mit `id`, `name` und `category` des Bestandteil-Typs), `activation_date`, `cancellation_date` und `deactivation_date` enthalten; nicht gesetzte Daten als `null`. `category` MUST der Name der Abo-Kategorie des Typs sein, `""`, wenn der Typ keiner Kategorie zugeordnet ist. Hat das Abo keine Bestandteile, MUST `parts` eine leere Liste sein.

#### Scenario: Probe- und regulärer Bestandteil
- **GIVEN** ein Abo mit einem Probe-Bestandteil und einem später aktivierten regulären Bestandteil, beide der Kategorie "Gemüse"
- **WHEN** es abgerufen wird
- **THEN** enthält `parts` beide Einträge mit Typ-Id, Typ-Name, Kategorie `Gemüse` und ihren drei Daten

#### Scenario: Typ ohne Kategorie
- **GIVEN** ein Bestandteil, dessen Typ keiner Kategorie zugeordnet ist
- **WHEN** das Abo abgerufen wird
- **THEN** ist `category` `""`

#### Scenario: Abo ohne Bestandteile
- **GIVEN** ein Abo ohne Bestandteile
- **WHEN** es abgerufen wird
- **THEN** ist `parts` eine leere Liste

### Requirement: Rechnungen am Abo
`GET /api/subscriptions/{id}` SHALL ein Feld `bills` liefern: **alle** Rechnungen des Hauptbezügers des Abos, auch solche, die nicht dieses Abo betreffen, aufsteigend nach Datum und Id sortiert. Hat das Abo keinen Hauptbezüger oder dieser keine Rechnungen, MUST `bills` eine leere Liste sein.

#### Scenario: Rechnungen anderer Mitglieder
- **GIVEN** eine Rechnung eines Mitglieds, das nicht Hauptbezüger des Abos ist
- **WHEN** das Abo abgerufen wird
- **THEN** fehlt diese Rechnung in `bills`

#### Scenario: Ohne Hauptbezüger
- **GIVEN** ein Abo ohne Hauptbezüger
- **WHEN** es abgerufen wird
- **THEN** ist `bills` eine leere Liste

### Requirement: Felder und Zuordnung der Rechnungen am Abo
Die Einträge von `bills` SHALL dieselben Felder wie `GET /api/bills/{id}` enthalten (`id`, `date`, `paid`, `amount`, `member_id`, `published`, `notification_sent`, `subscription_ids`, `open_amount`, `member`). Welche Rechnung dieses Abo betrifft, ist an `subscription_ids` erkennbar. Die OpenAPI-Beschreibung von `bills` MUST diese Zuordnung ausweisen.

#### Scenario: Offene und bezahlte Rechnung
- **GIVEN** ein Abo, dessen Hauptbezüger eine bezahlte und eine offene, zugestellte Rechnung hat
- **WHEN** das Abo abgerufen wird
- **THEN** enthält `bills` beide Rechnungen mit `id`, `date`, `paid`, `amount`, `published`, `notification_sent`, `subscription_ids`, `open_amount` und `member`

#### Scenario: Rechnung eines anderen Abos desselben Hauptbezügers
- **GIVEN** ein Hauptbezüger mit zwei Abos und einer Rechnung, die nur Bestandteile des zweiten Abos enthält
- **WHEN** das erste Abo abgerufen wird
- **THEN** enthält `bills` diese Rechnung, `subscription_ids` enthält aber nicht die Id des ersten Abos

### Requirement: Registrierungsdaten des Abos
`GET /api/subscriptions/{id}` SHALL zusätzlich `creation_date` (Erfassungsdatum, `YYYY-MM-DD` oder `null`, falls unbekannt), `start_date` (gewünschtes Startdatum, `YYYY-MM-DD`) und `depot` (Objekt mit `id` und `name` des Depots) liefern.

#### Scenario: Registriertes Abo
- **GIVEN** ein am 2026-11-02 erfasstes Abo mit gewünschtem Start am 2027-01-01 und Depot "Aarau"
- **WHEN** es mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `creation_date: "2026-11-02"`, `start_date: "2027-01-01"` und `depot` mit Id und Name `Aarau`

### Requirement: Soll und Probetage am Bestandteil-Typ
Der Typ eines Bestandteils (`parts[].type`) SHALL zusätzlich `required_assignments` (Soll-Einsätze pro Jahr, Zahl) und `trial_days` (Probetage, `0` ohne Probe) liefern. `trial_days > 0` MUST genau die Probe-Typen bezeichnen (so unterscheidet juntagrico Probe-Bestandteile); die OpenAPI-Beschreibung MUST dies festhalten. Bestehende Felder MUST unverändert bleiben.

#### Scenario: Regulärer und Probe-Typ
- **GIVEN** ein Abo mit Typ «Ganz» (8 Einsätze, keine Probe) und Probe-Typ (2 Einsätze, 30 Probetage)
- **WHEN** das Abo abgerufen wird
- **THEN** tragen die Typen `required_assignments` 8.0 bzw. 2.0 und `trial_days` 0 bzw. 30

### Requirement: Paketname des Bestandteil-Typs
Das Objekt `type` jedes Eintrags von `parts` SHALL das Feld `bundle_name` enthalten: den Namen des Abo-Pakets, zu dem der Typ gehört, `""` ohne Paketname. Das Feld ist additiv, bestehende Felder bleiben unverändert.

#### Scenario: Paketname unterscheidet sich vom Typnamen
- **GIVEN** ein Bestandteil des Typs «1 Einsatz» im Paket «Einsatz nachholen»
- **WHEN** das Abo abgerufen wird
- **THEN** ist `type.name` `1 Einsatz` und `type.bundle_name` `Einsatz nachholen`

#### Scenario: Typ ohne Paketname
- **GIVEN** ein Bestandteil, dessen Typ zu einem Paket ohne Namen gehört
- **WHEN** das Abo abgerufen wird
- **THEN** ist `type.bundle_name` `""`

### Requirement: Id des Bestandteils
Jeder Eintrag von `parts` SHALL das Feld `id` enthalten: die Id des Bestandteils. Das Feld ist additiv, bestehende Felder bleiben unverändert; die Reihenfolge der Bestandteile bleibt unverändert.

#### Scenario: Zwei Bestandteile desselben Typs
- **GIVEN** ein Abo mit zwei Bestandteilen desselben Typs
- **WHEN** das Abo abgerufen wird
- **THEN** tragen die beiden Einträge von `parts` verschiedene `id`

#### Scenario: Id bleibt über Abrufe stabil
- **WHEN** dasselbe Abo mit `GET /api/subscriptions/{id}` und in `GET /api/subscriptions?ids=…` abgerufen wird
- **THEN** tragen entsprechende Bestandteile dieselbe `id`

### Requirement: Mitgliedschaften am Abo
`GET /api/subscriptions/{id}` und die Einträge von `GET /api/subscriptions` SHALL ein Feld `memberships` liefern: alle tatsächlich erfassten Mitgliedschaften des Abos (Haupt- und Mitbezüger), auch noch nicht beigetretene und beendete, aufsteigend nach `id` sortiert. Die API MUST keine Einträge ergänzen und keine Daten ableiten; hat das Abo keine Mitgliedschaft, ist `memberships` eine leere Liste.

#### Scenario: Keine Mitgliedschaft erfunden
- **GIVEN** ein aktiviertes Abo ohne erfasste Mitgliedschaft
- **WHEN** das Abo abgerufen wird
- **THEN** ist `memberships` eine leere Liste

#### Scenario: Liste und Einzelabruf
- **WHEN** dasselbe Abo mit `GET /api/subscriptions/{id}` und in `GET /api/subscriptions?ids=…` abgerufen wird
- **THEN** ist `memberships` identisch

### Requirement: Felder der Mitgliedschaften am Abo
Jeder Eintrag von `memberships` MUST `member` (Objekt mit `id`, `first_name`, `last_name`), `join_date` (`YYYY-MM-DD`, `null` = Beitritt ausstehend) und `leave_date` (`YYYY-MM-DD`, `null` = offen) enthalten.

#### Scenario: Beitritt ausstehend
- **GIVEN** ein nicht aktiviertes Abo, dessen Hauptbezüger eine Mitgliedschaft ohne Beitrittsdatum hat
- **WHEN** das Abo abgerufen wird
- **THEN** enthält `memberships` einen Eintrag mit diesem Mitglied und `join_date: null`

#### Scenario: Beigetretenes Mitglied
- **GIVEN** ein Abo, dessen Hauptbezüger seit 2027-01-01 beigetreten ist
- **WHEN** das Abo abgerufen wird
- **THEN** trägt der Eintrag `join_date: "2027-01-01"` und `leave_date: null`
