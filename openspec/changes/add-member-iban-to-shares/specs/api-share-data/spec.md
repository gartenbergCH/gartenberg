## MODIFIED Requirements

### Requirement: Basisdaten des Anteilscheins
`GET /api/shares/{id}` SHALL zusätzlich `notes` (Notizen, leer als `""`) und `member` (haltendes Mitglied) liefern. `member` MUST ein Objekt mit `id`, `first_name`, `last_name`, `email` und `iban` sein.

#### Scenario: Anteilschein mit Notiz
- **GIVEN** ein Anteilschein mit Notiz, gehalten von einem Mitglied
- **WHEN** er mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `notes` und `member` mit `id`, `first_name`, `last_name`, `email`, `iban`

#### Scenario: Anteilschein ohne Notiz
- **GIVEN** ein Anteilschein ohne Notiz
- **WHEN** er abgerufen wird
- **THEN** ist `notes` `""`

## ADDED Requirements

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
