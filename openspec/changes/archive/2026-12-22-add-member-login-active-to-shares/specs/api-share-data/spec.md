# Spec Delta

## MODIFIED Requirements

### Requirement: Basisdaten des Anteilscheins
`GET /api/shares/{id}` SHALL zusätzlich `notes` (Notizen, leer als `""`) und `member` (haltendes Mitglied) liefern. `member` MUST ein Objekt mit `id`, `first_name`, `last_name`, `email`, `addr_street`, `addr_zipcode`, `addr_location`, `iban` und `login_active` sein.

#### Scenario: Anteilschein mit Notiz
- **GIVEN** ein Anteilschein mit Notiz, gehalten von einem Mitglied
- **WHEN** er mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `notes` und `member` mit `id`, `first_name`, `last_name`, `email`, `addr_street`, `addr_zipcode`, `addr_location`, `iban`, `login_active`

#### Scenario: Anteilschein ohne Notiz
- **GIVEN** ein Anteilschein ohne Notiz
- **WHEN** er abgerufen wird
- **THEN** ist `notes` `""`

## ADDED Requirements

### Requirement: Login-Status des Mitglieds am Anteilschein
`GET /api/shares/{id}` und `GET /api/shares` SHALL im Objekt `member` das Feld `login_active` als Boolean liefern. Es MUST `false` sein, wenn das Benutzerkonto deaktiviert ist oder das Deaktivierungsdatum des Mitglieds heute oder früher liegt, sonst `true`. Es MUST nie `null` sein und in der OpenAPI-Spezifikation als nicht nullbarer Boolean mit Beschreibung stehen.

#### Scenario: Aktives Login
- **GIVEN** ein Anteilschein, dessen Mitglied ein aktives Benutzerkonto und kein Deaktivierungsdatum hat
- **WHEN** er einzeln und über die Liste abgerufen wird
- **THEN** ist `member.login_active` beide Male `true`

#### Scenario: Benutzerkonto deaktiviert
- **GIVEN** ein Anteilschein, dessen Mitglied kein Deaktivierungsdatum hat
- **WHEN** das Benutzerkonto deaktiviert und der Anteilschein danach einzeln und über die Liste abgerufen wird
- **THEN** ist `member.login_active` beide Male `false`

#### Scenario: Mitglied deaktiviert
- **GIVEN** ein Anteilschein, dessen Mitglied das heutige Deaktivierungsdatum und ein weiterhin aktives Benutzerkonto hat
- **WHEN** er einzeln und über die Liste abgerufen wird
- **THEN** ist `member.login_active` beide Male `false`

#### Scenario: Deaktivierung in der Zukunft
- **GIVEN** ein Anteilschein, dessen Mitglied ein aktives Benutzerkonto und das Deaktivierungsdatum von morgen hat
- **WHEN** er abgerufen wird
- **THEN** ist `member.login_active` `true`

#### Scenario: Spezifikation
- **WHEN** `/api/openapi.json` abgerufen wird
- **THEN** ist `login_active` am Mitglied des Anteilscheins ein Pflichtfeld vom Typ `boolean`, nicht nullbar und mit Beschreibung

### Requirement: Login-Status nur am Anteilschein
`login_active` SHALL nicht in Rechnungen, Abos und der Work-History erscheinen. Benutzername, letzter Login und Berechtigungen des Benutzerkontos MUST in keiner Antwort der API enthalten sein.

#### Scenario: Andere Endpunkte
- **GIVEN** ein Mitglied mit Anteilschein, Rechnung und Abo (als Hauptbezüger)
- **WHEN** Rechnung, Abo und `work-history` abgerufen werden
- **THEN** enthält keine dieser Antworten `login_active`

#### Scenario: Keine weiteren Kontodaten
- **WHEN** ein Anteilschein abgerufen wird
- **THEN** enthält `member` ausser `login_active` keine Angaben zum Benutzerkonto

### Requirement: Konstante Abfragezahl der Anteilschein-Liste
Die Anzahl Datenbankabfragen von `GET /api/shares` MUST unabhängig von der Anzahl gelieferter Anteilscheine und ihrer Mitglieder sein.

#### Scenario: Mehr Anteilscheine
- **GIVEN** eine Liste mit einem Anteilschein und eine mit sechs Anteilscheinen verschiedener Mitglieder
- **WHEN** beide abgerufen werden
- **THEN** ist die Anzahl Datenbankabfragen gleich
