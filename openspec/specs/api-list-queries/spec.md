# api-list-queries Specification

## Purpose

Externe Systeme können Abos, Anteilscheine und Rechnungen gefiltert auflisten und mehrere Objekte in einem Aufruf abrufen, ohne jede Id einzeln abzufragen.

## Requirements

### Requirement: Listen liefern die Felder der Einzel-Endpunkte
`GET /api/subscriptions`, `GET /api/shares` und `GET /api/bills` SHALL ein JSON-Objekt mit `items` und `count` liefern. Die Elemente von `items` MUST dieselben Felder wie der jeweilige Einzel-Endpunkt enthalten und aufsteigend nach `id` sortiert sein. Mehrere Filter MUST mit UND verknüpft werden. Ohne Token gilt `401`.

#### Scenario: Leeres Ergebnis
- **WHEN** ein Filter keinen Treffer ergibt
- **THEN** antwortet die API mit `200`, `items` ist leer und `count` ist `0`

### Requirement: Listen erfordern einen Filter
Ein Aufruf eines Sammel-Endpunkts ohne mindestens einen Filter oder `ids` MUST mit `422` abgelehnt werden, damit nie der gesamte Bestand ausgeliefert wird. Datumsparameter MUST im Format `YYYY-MM-DD` angegeben werden, sonst `422`.

#### Scenario: Aufruf ohne Filter
- **WHEN** `/api/subscriptions` ohne Filter und ohne `ids` mit gültigem Token abgerufen wird
- **THEN** antwortet die API mit `422`

#### Scenario: Ungültiges Datum
- **WHEN** `/api/subscriptions?cancelled_since=gestern` abgerufen wird
- **THEN** antwortet die API mit `422`

### Requirement: Paginierung mit Gesamtzahl
Die Sammel-Endpunkte SHALL die Parameter `limit` (Standard 100, höchstens 500) und `offset` (Standard 0) unterstützen. `count` MUST immer die Gesamtzahl der Treffer ausweisen, unabhängig von `limit` und `offset`, sodass erkennbar ist, ob eine Antwort unvollständig ist (`offset + len(items) < count`). Ein `limit` über 500 oder negative Werte MUST mit `422` abgelehnt werden.

#### Scenario: Unvollständige Liste
- **GIVEN** 150 Rechnungen erfüllen den Filter
- **WHEN** `/api/bills?paid=false` ohne `limit` abgerufen wird
- **THEN** enthält `items` 100 Einträge und `count` ist `150`

#### Scenario: Nächste Seite
- **GIVEN** 150 Treffer
- **WHEN** `/api/bills?paid=false&offset=100` abgerufen wird
- **THEN** enthält `items` die restlichen 50 Einträge und `count` ist `150`

#### Scenario: Limit zu gross
- **WHEN** `limit=501` angegeben wird
- **THEN** antwortet die API mit `422`

### Requirement: Filter für Abos
`GET /api/subscriptions` SHALL die Filter `cancelled_since` (Abos mit Kündigungsdatum am oder nach dem Datum) und `created_since` (Abos mit Erstellungsdatum am oder nach dem Datum) unterstützen.

#### Scenario: Gekündigte Abos
- **GIVEN** ein Abo mit Kündigungsdatum 2026-11-10 und eines mit 2026-10-01 oder ohne Kündigung
- **WHEN** `/api/subscriptions?cancelled_since=2026-11-01` abgerufen wird
- **THEN** enthält die Liste nur das Abo vom 2026-11-10

#### Scenario: Neue Abos
- **GIVEN** ein heute erstelltes und ein früher erstelltes Abo
- **WHEN** `/api/subscriptions?created_since=<heutiges Datum>` abgerufen wird
- **THEN** enthält die Liste nur das heute erstellte Abo

### Requirement: Filter für Anteilscheine
`GET /api/shares` SHALL den Filter `cancelled_since` (Anteilscheine mit Kündigungsdatum `cancelled_date` am oder nach dem Datum) unterstützen.

#### Scenario: Gekündigte Anteilscheine
- **GIVEN** ein am 2026-11-10 gekündigter, ein früher gekündigter und ein nicht gekündigter Anteilschein
- **WHEN** `/api/shares?cancelled_since=2026-11-01` abgerufen wird
- **THEN** enthält die Liste nur den am 2026-11-10 gekündigten Anteilschein

### Requirement: Filter für Rechnungen
`GET /api/bills` SHALL die Filter `paid` (Boolean), `member_id` und `since` (Rechnungsdatum am oder nach dem Datum) unterstützen.

#### Scenario: Offene Rechnungen
- **GIVEN** eine bezahlte und eine offene Rechnung
- **WHEN** `/api/bills?paid=false` abgerufen wird
- **THEN** enthält die Liste nur die offene Rechnung

#### Scenario: Rechnungen eines Mitglieds seit Datum
- **GIVEN** Rechnungen von zwei Mitgliedern, eine davon vor dem Stichtag
- **WHEN** `/api/bills?member_id=<id>&since=<Stichtag>` abgerufen wird
- **THEN** enthält die Liste nur die Rechnungen dieses Mitglieds ab dem Stichtag

### Requirement: Batch-Abruf per ids
Die drei Sammel-Endpunkte SHALL den Parameter `ids` (kommagetrennte Ids, höchstens 100) unterstützen und genau die existierenden Objekte dieser Ids liefern. Unbekannte Ids MUST ohne Fehler ausgelassen werden (kein `404`). Nicht numerische Ids oder mehr als 100 Ids MUST mit `422` abgelehnt werden. `ids` kann mit den übrigen Filtern kombiniert werden.

#### Scenario: Mehrere Ids
- **GIVEN** die Abos 1, 2 und 3 existieren
- **WHEN** `/api/subscriptions?ids=1,3` abgerufen wird
- **THEN** enthält `items` genau die Abos 1 und 3

#### Scenario: Unbekannte Id im Batch
- **WHEN** `/api/bills?ids=<existierende Id>,999999` abgerufen wird
- **THEN** antwortet die API mit `200` und `items` mit nur der existierenden Rechnung

#### Scenario: Zu viele oder ungültige Ids
- **WHEN** `ids` mehr als 100 Einträge oder einen nicht numerischen Eintrag enthält
- **THEN** antwortet die API mit `422`
