## ADDED Requirements

### Requirement: Zustellung, offener Betrag und Person der Rechnung
`GET /api/bills/{id}` SHALL zusätzlich `published` (Boolean, Rechnung dem Mitglied zugestellt), `open_amount` (Zahl) und `member` (Person der Rechnung) liefern. `open_amount` MUST den Rechnungsbetrag `amount` abzüglich der Summe aller zur Rechnung erfassten Zahlungen ausweisen, auf zwei Nachkommastellen gerundet; `amount` bleibt unverändert der Rechnungsbetrag. `member` MUST ein Objekt mit `id`, `first_name`, `last_name` und `email` sein; `member_id` bleibt erhalten und entspricht `member.id`.

#### Scenario: Zugestellte Rechnung ohne Zahlung
- **GIVEN** eine zugestellte Rechnung über 120.50 ohne Zahlungen
- **WHEN** sie mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `published: true`, `amount: 120.5` und `open_amount: 120.5`

#### Scenario: Teilzahlung
- **GIVEN** eine Rechnung über 120.50 mit zwei Zahlungen über 50.00 und 20.25
- **WHEN** sie abgerufen wird
- **THEN** ist `open_amount` `50.25` und `amount` weiterhin `120.5`

#### Scenario: Nicht zugestellte Rechnung
- **GIVEN** eine Rechnung, die dem Mitglied noch nicht zugestellt wurde
- **WHEN** sie abgerufen wird
- **THEN** ist `published` `false`

#### Scenario: Person der Rechnung
- **GIVEN** eine Rechnung eines Mitglieds
- **WHEN** sie abgerufen wird
- **THEN** enthält `member` `id`, `first_name`, `last_name` und `email` dieses Mitglieds und `member_id` ist dessen Id
