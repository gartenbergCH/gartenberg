# api-share-data Specification

## Purpose

Externe Systeme können die Datumsangaben eines Anteilscheins per Id abrufen.

## Requirements

### Requirement: Anteilschein-Daten per Id
`GET /api/shares/{id}` SHALL für einen existierenden Anteilschein ein JSON-Objekt mit `id`, `paid_date` (Bezahlt am), `cancelled_date` (Gekündigt am), `termination_date` (Gekündigt auf) und `payback_date` (Zurückbezahlt am) liefern. Datumswerte MUST im Format `YYYY-MM-DD` ausgegeben werden, ein nicht gesetztes Datum als `null`.

#### Scenario: Anteilschein mit allen Daten
- **GIVEN** ein Anteilschein mit allen vier Daten gesetzt
- **WHEN** er mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` die vier Daten als `YYYY-MM-DD`

#### Scenario: Anteilschein ohne Kündigung
- **GIVEN** ein bezahlter, nicht gekündigter Anteilschein
- **WHEN** er abgerufen wird
- **THEN** sind `cancelled_date`, `termination_date` und `payback_date` `null`

#### Scenario: Unbekannte Id
- **WHEN** eine nicht existierende Id abgerufen wird
- **THEN** antwortet die API mit `404`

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

### Requirement: Wert des Anteilscheins
`GET /api/shares/{id}` und `GET /api/shares` SHALL zusätzlich `value` liefern: den Wert des Anteilscheins in CHF als Dezimalzahl in einem String mit zwei Nachkommastellen (z.B. `"250.00"`). Bestehende Felder, darunter `paid_date`, MUST unverändert bleiben.

#### Scenario: Anteilschein mit Wert
- **GIVEN** ein Anteilschein mit Wert 250 CHF
- **WHEN** er mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `value: "250.00"` und weiterhin `paid_date`

#### Scenario: Wert in der Liste
- **GIVEN** zwei Anteilscheine mit Wert 250 und 100.50 CHF
- **WHEN** `GET /api/shares?ids=…` abgerufen wird
- **THEN** tragen die Elemente von `items` `value` `"250.00"` bzw. `"100.50"`

### Requirement: IBAN des Mitglieds am Anteilschein
`GET /api/shares/{id}` und `GET /api/shares` SHALL im Objekt `member` das Feld `iban` liefern: die IBAN des Mitglieds als String, genau so wie in juntagrico erfasst (ohne Umformatierung, Kürzung oder Prüfung). Ist keine IBAN erfasst, MUST `iban` `""` sein. Das Feld MUST nur mit gültigem Token abrufbar sein. `iban` SHALL nicht in Rechnungen, im Hauptbezüger der Abos und in der Work-History erscheinen.

#### Scenario: Mitglied mit IBAN
- **GIVEN** ein Anteilschein, dessen Mitglied die IBAN `CH93 0076 2011 6238 5295 7` erfasst hat
- **WHEN** er mit gültigem Token abgerufen wird
- **THEN** enthält `member` `iban` `"CH93 0076 2011 6238 5295 7"` mit den Leerzeichen wie erfasst

#### Scenario: IBAN in der Liste
- **GIVEN** zwei Anteilscheine von Mitgliedern mit unterschiedlicher IBAN
- **WHEN** `GET /api/shares?ids=…` abgerufen wird
- **THEN** trägt `member` jedes Elements von `items` die IBAN des jeweiligen Mitglieds

#### Scenario: Mitglied ohne IBAN
- **GIVEN** ein Anteilschein, dessen Mitglied keine IBAN erfasst hat
- **WHEN** er abgerufen wird
- **THEN** ist `member.iban` `""`

#### Scenario: Ohne Token
- **WHEN** `GET /api/shares/{id}` ohne gültiges Token aufgerufen wird
- **THEN** antwortet die API mit `401` und die Antwort enthält keine IBAN

#### Scenario: Keine IBAN in anderen Endpunkten
- **GIVEN** ein Mitglied mit erfasster IBAN, das Anteilschein, Rechnung und Abo (als Hauptbezüger) hat
- **WHEN** Rechnung, Abo und `work-history` des Mitglieds abgerufen werden
- **THEN** enthält keine dieser Antworten das Feld `iban`

### Requirement: Adresse des Mitglieds am Anteilschein
`GET /api/shares/{id}` und `GET /api/shares` SHALL im Objekt `member` die Felder `addr_street` (Strasse), `addr_zipcode` (PLZ) und `addr_location` (Ort) liefern, jeweils als String genau so wie in juntagrico erfasst (ohne Umformatierung, Kürzung oder Prüfung). Ist ein Wert nicht erfasst, MUST er `""` sein. Die Felder MUST nur mit gültigem Token abrufbar sein.

#### Scenario: Mitglied mit Adresse
- **GIVEN** ein Anteilschein, dessen Mitglied die Adresse «Musterweg 7», «5000», «Aarau» erfasst hat
- **WHEN** er mit gültigem Token abgerufen wird
- **THEN** enthält `member` `addr_street` `"Musterweg 7"`, `addr_zipcode` `"5000"`, `addr_location` `"Aarau"` und weiterhin `iban`

#### Scenario: Adresse in der Liste
- **GIVEN** zwei Anteilscheine von Mitgliedern mit unterschiedlicher Adresse
- **WHEN** `GET /api/shares?ids=…` abgerufen wird
- **THEN** trägt `member` jedes Elements von `items` die Adresse des jeweiligen Mitglieds

#### Scenario: Adresse nicht erfasst
- **GIVEN** ein Anteilschein, dessen Mitglied einen leeren Adresswert hat
- **WHEN** er abgerufen wird
- **THEN** ist der entsprechende Wert in `member` `""`

#### Scenario: Ohne Token
- **WHEN** `GET /api/shares/{id}` ohne gültiges Token aufgerufen wird
- **THEN** antwortet die API mit `401` und die Antwort enthält keine Adresse

### Requirement: Datensparsamkeit beim Mitglied des Anteilscheins
`member` im Anteilschein SHALL keine Bemerkungen zum Mitglied (`notes`) enthalten. Rechnungen und die Work-History SHALL die Adressfelder des Mitglieds nicht erhalten.

#### Scenario: Keine Bemerkungen und keine Adresse in anderen Endpunkten
- **GIVEN** ein Mitglied mit Adresse und Bemerkungen, das Anteilschein und Rechnung hat
- **WHEN** Anteilschein, Rechnung und `work-history` abgerufen werden
- **THEN** enthält `member` im Anteilschein kein `notes`, und Rechnung sowie `work-history` enthalten keine Adressfelder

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

### Requirement: Login-Status nur am Anteilschein und am Mitglied
`login_active` SHALL nur am Mitglied des Anteilscheins und in `GET /api/members/{id}` erscheinen, nicht in Rechnungen, Abos und der Work-History. Benutzername, letzter Login und Berechtigungen des Benutzerkontos MUST in keiner Antwort der API enthalten sein.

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

### Requirement: Ausgeliehen-Flag am Anteilschein
`GET /api/shares/{id}` und `GET /api/shares` SHALL zusätzlich `borrowed` als Boolean liefern: `true`, wenn der Anteilschein als ausgeliehen erfasst ist, sonst `false`. Das Feld MUST nie `null` sein und in der OpenAPI-Spezifikation als nicht nullbares Pflichtfeld mit Beschreibung stehen. Bestehende Felder MUST unverändert bleiben.

#### Scenario: Ausgeliehener Anteilschein
- **GIVEN** ein als ausgeliehen erfasster Anteilschein
- **WHEN** er einzeln und über die Liste abgerufen wird
- **THEN** ist `borrowed` beide Male `true`

#### Scenario: Flag nie erfasst
- **GIVEN** ein Anteilschein, für den das Flag nie erfasst wurde
- **WHEN** er einzeln und über die Liste abgerufen wird
- **THEN** ist `borrowed` beide Male `false`

#### Scenario: Flag wieder entfernt
- **GIVEN** ein Anteilschein, dessen Flag gesetzt und wieder entfernt wurde
- **WHEN** er abgerufen wird
- **THEN** ist `borrowed` `false`

#### Scenario: Spezifikation
- **WHEN** `/api/openapi.json` abgerufen wird
- **THEN** ist `borrowed` am Anteilschein ein Pflichtfeld vom Typ `boolean`, nicht nullbar und mit Beschreibung
