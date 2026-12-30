# api-bill-data Specification

## Purpose

Externe Systeme können Bezahlstatus und Betrag einer Rechnung per Id abrufen.

## Requirements

### Requirement: Rechnungs-Daten per Id
`GET /api/bills/{id}` SHALL für eine existierende Rechnung ein JSON-Objekt mit `id`, `paid` (Boolean, bezahlt ja/nein) und `amount` (Rechnungsbetrag als Zahl) liefern.

#### Scenario: Bezahlte Rechnung
- **GIVEN** eine als bezahlt markierte Rechnung über 120.50
- **WHEN** sie mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `paid: true` und `amount: 120.5`

#### Scenario: Offene Rechnung
- **GIVEN** eine nicht bezahlte Rechnung
- **WHEN** sie abgerufen wird
- **THEN** ist `paid` `false`

#### Scenario: Unbekannte Id
- **WHEN** eine nicht existierende Id abgerufen wird
- **THEN** antwortet die API mit `404`

### Requirement: Rechnungsdatum und Mitglied
`GET /api/bills/{id}` SHALL zusätzlich `date` (Rechnungsdatum, `YYYY-MM-DD`) und `member_id` (Id des Mitglieds, dem die Rechnung gehört) liefern.

#### Scenario: Rechnung mit Datum
- **GIVEN** eine Rechnung vom 2026-11-02 eines Mitglieds
- **WHEN** sie mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `date: "2026-11-02"` und die `member_id` dieses Mitglieds

### Requirement: Zustellung und offener Betrag der Rechnung
`GET /api/bills/{id}` SHALL zusätzlich `published` (Boolean, Rechnung für das Mitglied veröffentlicht, also in juntagrico sichtbar; sagt nichts über den Versand einer Benachrichtigung aus) und `open_amount` (Zahl) liefern. `open_amount` MUST den Rechnungsbetrag `amount` abzüglich der Summe aller zur Rechnung erfassten Zahlungen ausweisen, auf zwei Nachkommastellen gerundet; `amount` bleibt unverändert der Rechnungsbetrag.

#### Scenario: Zugestellte Rechnung ohne Zahlung
- **GIVEN** eine veröffentlichte Rechnung über 120.50 ohne Zahlungen
- **WHEN** sie mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `published: true`, `amount: 120.5` und `open_amount: 120.5`

#### Scenario: Teilzahlung
- **GIVEN** eine Rechnung über 120.50 mit zwei Zahlungen über 50.00 und 20.25
- **WHEN** sie abgerufen wird
- **THEN** ist `open_amount` `50.25` und `amount` weiterhin `120.5`

#### Scenario: Nicht zugestellte Rechnung
- **GIVEN** eine Rechnung, die noch nicht veröffentlicht wurde
- **WHEN** sie abgerufen wird
- **THEN** ist `published` `false`

### Requirement: Person der Rechnung
`GET /api/bills/{id}` SHALL zusätzlich `member` (Person der Rechnung) liefern. `member` MUST ein Objekt mit `id`, `first_name`, `last_name` und `email` sein; `member_id` bleibt erhalten und entspricht `member.id`.

#### Scenario: Person der Rechnung
- **GIVEN** eine Rechnung eines Mitglieds
- **WHEN** sie abgerufen wird
- **THEN** enthält `member` `id`, `first_name`, `last_name` und `email` dieses Mitglieds und `member_id` ist dessen Id

### Requirement: Benachrichtigung zur Rechnung
`GET /api/bills/{id}` und die Einträge von `GET /api/bills` SHALL zusätzlich `notification_sent` (Boolean: Benachrichtigung zur Rechnung als versandt markiert) liefern. `notification_sent` und `published` sind unabhängig voneinander. Ein Zeitpunkt des Versands wird nicht geliefert, weil juntagrico-billing keinen erfasst.

#### Scenario: Veröffentlicht, Benachrichtigung noch nicht versandt
- **GIVEN** eine veröffentlichte Rechnung, deren Benachrichtigung nicht als versandt markiert ist
- **WHEN** sie abgerufen wird
- **THEN** ist `published` `true` und `notification_sent` `false`

#### Scenario: Benachrichtigung versandt
- **GIVEN** eine Rechnung mit gesetztem Versandkennzeichen
- **WHEN** sie abgerufen wird
- **THEN** ist `notification_sent` `true`

### Requirement: Abos der Rechnung
`GET /api/bills/{id}` und die Einträge von `GET /api/bills` SHALL zusätzlich `subscription_ids` (Liste der Ids der Abos, deren Bestandteile auf der Rechnung stehen, aufsteigend, ohne Duplikate) liefern. `subscription_ids` MUST `[]` sein, wenn die Rechnung keine Bestandteil-Position enthält.

#### Scenario: Rechnung mit Bestandteilen zweier Abos
- **GIVEN** eine Rechnung mit Positionen für je einen Bestandteil der Abos 5 und 7 (Bestandteil des Abos 5 doppelt)
- **WHEN** sie abgerufen wird
- **THEN** ist `subscription_ids` `[5, 7]`

#### Scenario: Rechnung ohne Bestandteil-Position
- **GIVEN** eine Rechnung nur mit freien Positionen
- **WHEN** sie abgerufen wird
- **THEN** ist `subscription_ids` `[]`
