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
`GET /api/subscriptions/{id}` SHALL zusätzlich `end_date` (Enddatum), `notes` (Notizen, Text, leer als `""`) und `primary_member` (Hauptbezüger) liefern. `primary_member` MUST ein Objekt mit `id`, `first_name`, `last_name` und `email` sein oder `null`, wenn das Abo keinen Hauptbezüger hat. `end_date` MUST als `YYYY-MM-DD` oder `null` ausgegeben werden.

#### Scenario: Abo mit Hauptbezüger
- **GIVEN** ein Abo mit Hauptbezüger, Enddatum und Notiz
- **WHEN** es mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `end_date`, `notes` und `primary_member` mit `id`, `first_name`, `last_name`, `email`

#### Scenario: Abo ohne Hauptbezüger und Enddatum
- **GIVEN** ein Abo ohne Hauptbezüger, ohne Enddatum und ohne Notiz
- **WHEN** es abgerufen wird
- **THEN** sind `primary_member` und `end_date` `null` und `notes` ist `""`

### Requirement: Bestandteile des Abos
`GET /api/subscriptions/{id}` SHALL ein Feld `parts` liefern: eine Liste aller Bestandteile des Abos. Jeder Eintrag MUST `type` (Objekt mit `id` und `name` des Bestandteil-Typs), `activation_date`, `cancellation_date` und `deactivation_date` enthalten; nicht gesetzte Daten als `null`. Hat das Abo keine Bestandteile, MUST `parts` eine leere Liste sein.

#### Scenario: Probe- und regulärer Bestandteil
- **GIVEN** ein Abo mit einem Probe-Bestandteil und einem später aktivierten regulären Bestandteil
- **WHEN** es abgerufen wird
- **THEN** enthält `parts` beide Einträge mit Typ-Id, Typ-Name und ihren drei Daten

#### Scenario: Abo ohne Bestandteile
- **GIVEN** ein Abo ohne Bestandteile
- **WHEN** es abgerufen wird
- **THEN** ist `parts` eine leere Liste

### Requirement: Rechnungen am Abo
`GET /api/subscriptions/{id}` SHALL ein Feld `bills` liefern: die Rechnungen des Hauptbezügers des Abos, jeweils mit `id`, `date` (Rechnungsdatum, `YYYY-MM-DD`), `paid` (Boolean) und `amount` (Zahl), aufsteigend nach Datum und Id sortiert. Hat das Abo keinen Hauptbezüger oder dieser keine Rechnungen, MUST `bills` eine leere Liste sein.

#### Scenario: Offene und bezahlte Rechnung
- **GIVEN** ein Abo, dessen Hauptbezüger eine bezahlte und eine offene Rechnung hat
- **WHEN** das Abo abgerufen wird
- **THEN** enthält `bills` beide Rechnungen mit `id`, `date`, `paid` und `amount`

#### Scenario: Rechnungen anderer Mitglieder
- **GIVEN** eine Rechnung eines Mitglieds, das nicht Hauptbezüger des Abos ist
- **WHEN** das Abo abgerufen wird
- **THEN** fehlt diese Rechnung in `bills`

#### Scenario: Ohne Hauptbezüger
- **GIVEN** ein Abo ohne Hauptbezüger
- **WHEN** es abgerufen wird
- **THEN** ist `bills` eine leere Liste
