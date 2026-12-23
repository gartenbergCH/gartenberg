# Spec Delta

## RENAMED Requirements

- FROM: `### Requirement: Login-Status nur am Anteilschein`
- TO: `### Requirement: Login-Status nur am Anteilschein und am Mitglied`

## MODIFIED Requirements

### Requirement: Login-Status nur am Anteilschein und am Mitglied
`login_active` SHALL nur am Mitglied des Anteilscheins und in `GET /api/members/{id}` erscheinen, nicht in Rechnungen, Abos und der Work-History. Benutzername, letzter Login und Berechtigungen des Benutzerkontos MUST in keiner Antwort der API enthalten sein.

#### Scenario: Andere Endpunkte
- **GIVEN** ein Mitglied mit Anteilschein, Rechnung und Abo (als Hauptbezüger)
- **WHEN** Rechnung, Abo und `work-history` abgerufen werden
- **THEN** enthält keine dieser Antworten `login_active`

#### Scenario: Keine weiteren Kontodaten
- **WHEN** ein Anteilschein abgerufen wird
- **THEN** enthält `member` ausser `login_active` keine Angaben zum Benutzerkonto
