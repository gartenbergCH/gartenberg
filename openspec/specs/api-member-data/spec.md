# api-member-data Specification

## Purpose

Externe Systeme können die Stammdaten und den Login-Status eines Mitglieds per Id abrufen, unabhängig davon, ob es einen Anteilschein oder ein Abo hat.

## Requirements

### Requirement: Mitglied per Id
`GET /api/members/{id}` SHALL für jedes existierende Mitglied `200` und ein JSON-Objekt mit `id`, `first_name`, `last_name`, `email` und `login_active` liefern, auch für deaktivierte Mitglieder und solche ohne Anteilschein oder Abo. Bei unbekannter Id MUST die Antwort `404` lauten, ohne gültiges Token `401`.

#### Scenario: Mitglied ohne Anteilschein und Abo
- **GIVEN** ein aktives Mitglied ohne Anteilschein und ohne Abo
- **WHEN** es mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` seine `id`, `first_name`, `last_name`, `email` und `login_active: true`

#### Scenario: Deaktiviertes Mitglied
- **GIVEN** ein Mitglied mit einem Deaktivierungsdatum in der Vergangenheit
- **WHEN** es abgerufen wird
- **THEN** antwortet die API mit `200` und nicht mit `404`

#### Scenario: Anteilschein umgehängt
- **GIVEN** ein Anteilschein, der von Mitglied A auf Mitglied B umgehängt wurde, und A mit deaktiviertem Benutzerkonto
- **WHEN** A und der Anteilschein abgerufen werden
- **THEN** liefert `/api/members/{A}` A mit `login_active: false`, und `member` am Anteilschein ist B

#### Scenario: Unbekannte Id
- **WHEN** eine nicht existierende Id mit gültigem Token abgerufen wird
- **THEN** antwortet die API mit `404` und einem JSON-Objekt mit `detail`

#### Scenario: Ohne Token
- **WHEN** ein existierendes Mitglied ohne gültiges Token abgerufen wird
- **THEN** antwortet die API mit `401` und die Antwort enthält keine Angaben zum Mitglied

### Requirement: Login-Status des Mitglieds
`login_active` SHALL am Mitglied dieselbe Bedeutung haben wie `member.login_active` am Anteilschein: `false`, wenn das Benutzerkonto deaktiviert ist oder das Deaktivierungsdatum des Mitglieds heute oder früher liegt, sonst `true`. Es MUST nie `null` sein.

#### Scenario: Benutzerkonto deaktiviert
- **GIVEN** ein Mitglied ohne Deaktivierungsdatum, dessen Benutzerkonto deaktiviert ist
- **WHEN** es abgerufen wird
- **THEN** ist `login_active` `false`

#### Scenario: Deaktivierungsdatum heute
- **GIVEN** ein Mitglied mit dem heutigen Deaktivierungsdatum und aktivem Benutzerkonto
- **WHEN** es abgerufen wird
- **THEN** ist `login_active` `false`

#### Scenario: Deaktivierungsdatum morgen
- **GIVEN** ein Mitglied mit dem Deaktivierungsdatum von morgen und aktivem Benutzerkonto
- **WHEN** es abgerufen wird
- **THEN** ist `login_active` `true`

### Requirement: Datensparsamkeit am Mitglied
`GET /api/members/{id}` SHALL ausser `id`, `first_name`, `last_name`, `email` und `login_active` keine Felder liefern, insbesondere keine Adresse, IBAN, Bemerkungen oder weiteren Angaben zum Benutzerkonto.

#### Scenario: Nur die fünf Felder
- **GIVEN** ein Mitglied mit erfasster Adresse, IBAN und Bemerkungen
- **WHEN** es abgerufen wird
- **THEN** enthält die Antwort genau `id`, `first_name`, `last_name`, `email` und `login_active`

### Requirement: Mitglied in der OpenAPI-Spezifikation
Die OpenAPI-Spezifikation SHALL `GET /api/members/{id}` mit den Antworten `200`, `401` und `404` beschreiben. `login_active` MUST dort ein nicht nullbares Pflichtfeld vom Typ `boolean` mit Beschreibung sein.

#### Scenario: Spezifikation
- **WHEN** `/api/openapi.json` abgerufen wird
- **THEN** enthält sie den Pfad mit den drei Antworten, und `login_active` ist ein nicht nullbares Pflichtfeld vom Typ `boolean` mit Beschreibung
