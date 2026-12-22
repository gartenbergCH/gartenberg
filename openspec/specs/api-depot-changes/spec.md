# api-depot-changes Specification

## Purpose

Externe Systeme können Depotänderungen von Abos abrufen, ausstehende wie bereits angewendete, um daraus Prozesse zu starten.

## Requirements

### Requirement: Gemeldete Depotänderung wird aufgezeichnet
Wird an einem Abo ein zukünftiges Depot gesetzt, das vom aktuellen abweicht, SHALL das System eine Depotänderung mit altem Depot, neuem Depot und Meldezeitpunkt im Status `pending` aufzeichnen. Erneutes Speichern ohne Änderung der Depots MUST keine weitere Aufzeichnung erzeugen.

#### Scenario: Mitglied meldet einen Wechsel
- **GIVEN** ein aktives Abo mit Depot «Aarau»
- **WHEN** das Mitglied den Wechsel zu «Baden» meldet
- **THEN** besteht eine Depotänderung von «Aarau» nach «Baden» mit Status `pending` und gesetztem `requested_at`

#### Scenario: Abo wird ohne Depotänderung gespeichert
- **GIVEN** ein Abo mit ausstehender Depotänderung
- **WHEN** nur die Notiz des Abos geändert wird
- **THEN** besteht weiterhin genau eine Depotänderung mit unverändertem Zeitpunkt

### Requirement: Anwenden schliesst die ausstehende Änderung ab
Wird das neue Depot einer ausstehenden Änderung zum aktuellen Depot des Abos, SHALL dieselbe Depotänderung den Status `applied` und den Zeitpunkt der Anwendung erhalten. Ihre `id` und ihr Meldezeitpunkt MUST unverändert bleiben.

#### Scenario: Bestätigung über die Liste
- **GIVEN** eine ausstehende Änderung von «Aarau» nach «Baden»
- **WHEN** sie in der Verwaltung bestätigt wird
- **THEN** hat dieselbe Depotänderung Status `applied` und ein gesetztes `applied_at`

#### Scenario: Gleichzeitige Bestätigung
- **GIVEN** eine ausstehende Änderung von «Aarau» nach «Baden»
- **WHEN** sie zweimal gleichzeitig bestätigt wird
- **THEN** besteht genau eine Depotänderung mit Status `applied`

#### Scenario: Anwendung konnte nicht aufgezeichnet werden
- **GIVEN** eine Änderung, deren Anwendung wegen eines Fehlers nicht aufgezeichnet wurde
- **WHEN** das Abo das nächste Mal gespeichert wird
- **THEN** hat die Depotänderung Status `applied` und nicht `withdrawn`

### Requirement: Sofort wirksame Änderung wird aufgezeichnet
Wird das aktuelle Depot eines bestehenden Abos geändert, ohne dass eine passende Änderung aussteht, SHALL das System eine Depotänderung mit Status `applied` aufzeichnen, deren `requested_at` `null` ist. Das Erfassen eines neuen Abos MUST nicht als Depotänderung zählen.

#### Scenario: Direkte Änderung im Admin
- **GIVEN** ein aktives Abo mit Depot «Aarau»
- **WHEN** im Admin das Depot direkt auf «Baden» gesetzt wird
- **THEN** besteht eine Depotänderung von «Aarau» nach «Baden» mit Status `applied` und `requested_at: null`

#### Scenario: Noch nicht aktives Abo
- **GIVEN** ein noch nicht aktiviertes Abo
- **WHEN** das Mitglied das Depot wechselt
- **THEN** besteht eine Depotänderung mit Status `applied`

#### Scenario: Neues Abo
- **WHEN** ein Abo mit einem Depot erfasst wird
- **THEN** entsteht keine Depotänderung

#### Scenario: Direkte Änderung bei ausstehendem Wechsel zu einem anderen Depot
- **GIVEN** eine ausstehende Änderung von «Aarau» nach «Baden»
- **WHEN** im Admin das aktuelle Depot auf «Brugg» gesetzt wird und das zukünftige bleibt
- **THEN** besteht zusätzlich eine angewendete Änderung von «Aarau» nach «Brugg», und die ausstehende führt neu von «Brugg» nach «Baden»

### Requirement: Rückzug und Ersatz einer ausstehenden Änderung
Wird das zukünftige Depot geleert, auf das aktuelle Depot gesetzt oder durch ein anderes ersetzt, SHALL die ausstehende Depotänderung den Status `withdrawn` und den Zeitpunkt des Rückzugs erhalten. Bei einem Ersatz MUST zusätzlich eine neue ausstehende Depotänderung entstehen. Je Abo steht damit höchstens eine Änderung aus.

#### Scenario: Zukünftiges Depot geleert
- **GIVEN** eine ausstehende Änderung nach «Baden»
- **WHEN** das zukünftige Depot im Admin geleert wird
- **THEN** hat die Depotänderung Status `withdrawn` und ein gesetztes `withdrawn_at`

#### Scenario: Mitglied wählt wieder das aktuelle Depot
- **GIVEN** ein aktives Abo mit Depot «Aarau» und ausstehender Änderung nach «Baden»
- **WHEN** das Mitglied wieder «Aarau» wählt
- **THEN** hat die Depotänderung Status `withdrawn`, und es entsteht keine neue

#### Scenario: Anderes Depot gewählt
- **GIVEN** eine ausstehende Änderung nach «Baden»
- **WHEN** das Mitglied stattdessen «Brugg» wählt
- **THEN** ist die Änderung nach «Baden» `withdrawn` und eine neue nach «Brugg» `pending`

### Requirement: Übernahme bei der Einführung
Bei der Einführung bereits ausstehende Depotänderungen SHALL mit Status `pending` und `requested_at: null` übernommen werden. Früher angewendete Änderungen sind nicht ermittelbar und MUST nicht abgeleitet werden; die OpenAPI-Beschreibung MUST auf den Beginn der Aufzeichnung mit der Einführung hinweisen.

#### Scenario: Ausstehende Änderung vor der Einführung
- **GIVEN** ein Abo mit zukünftigem Depot vor der Einführung
- **WHEN** die Aufzeichnung eingeführt wird
- **THEN** besteht eine Depotänderung mit Status `pending` und `requested_at: null`

### Requirement: Depotänderung per Id
`GET /api/depot-changes/{id}` SHALL mit gültigem Token `id`, `subscription_id`, `status` (`pending`, `applied`, `withdrawn`), `old_depot` und `new_depot` (je `id` und `name`) sowie `requested_at`, `applied_at` und `withdrawn_at` (ISO 8601 mit Zeitzone oder `null`) liefern. Eine unbekannte Id MUST `404` ergeben, ein fehlendes oder falsches Token `401`.

#### Scenario: Angewendete Änderung
- **GIVEN** eine gemeldete und angewendete Depotänderung
- **WHEN** sie mit gültigem Token abgerufen wird
- **THEN** antwortet die API mit `200`, `status` ist `applied`, `requested_at` und `applied_at` sind gesetzt und `withdrawn_at` ist `null`

#### Scenario: Unbekannte Id
- **WHEN** eine nicht existierende Id abgerufen wird
- **THEN** antwortet die API mit `404`

#### Scenario: Ohne Token
- **WHEN** eine Depotänderung ohne Token abgerufen wird
- **THEN** antwortet die API mit `401`

### Requirement: Gelöschtes Depot bleibt benannt
Die Aufzeichnung SHALL das Löschen eines Depots nicht verhindern. Für ein gelöschtes Depot MUST die API `id: null` und den zuletzt aufgezeichneten Namen liefern.

#### Scenario: Altes Depot gelöscht
- **GIVEN** eine angewendete Änderung von «Aarau» nach «Baden»
- **WHEN** das nicht mehr verwendete Depot «Aarau» gelöscht und die Änderung abgerufen wird
- **THEN** ist `old_depot` `{"id": null, "name": "Aarau"}`

### Requirement: Depotänderungen auflisten
`GET /api/depot-changes` SHALL `items` mit den Feldern des Einzelabrufs, aufsteigend nach `id`, und `count` liefern. Filter sind `status`, `changed_since`, `subscription_id` und `ids`, mit UND verknüpft. Ohne Filter, bei ungültigem Wert oder mehr als 100 `ids` MUST die API mit `422` antworten. `limit` (Standard 100, höchstens 500) und `offset` gelten wie bei den übrigen Listen.

#### Scenario: Ausstehende Änderungen
- **GIVEN** je eine ausstehende, angewendete und zurückgezogene Änderung
- **WHEN** `/api/depot-changes?status=pending` abgerufen wird
- **THEN** enthält die Liste nur die ausstehende

#### Scenario: Änderungen eines Abos
- **GIVEN** Depotänderungen an zwei Abos
- **WHEN** `/api/depot-changes?subscription_id=<Id des ersten>` abgerufen wird
- **THEN** enthält die Liste nur die Änderungen des ersten Abos

#### Scenario: Ohne Filter
- **WHEN** `/api/depot-changes` ohne Filter abgerufen wird
- **THEN** antwortet die API mit `422`

#### Scenario: Unbekannter Status
- **WHEN** `/api/depot-changes?status=offen` abgerufen wird
- **THEN** antwortet die API mit `422`

### Requirement: Filter nach Zeitpunkt der letzten Änderung
`changed_since` (`YYYY-MM-DD`) SHALL alle Depotänderungen liefern, die an diesem Tag oder später gemeldet, angewendet oder zurückgezogen wurden; massgebend ist der Tag in der Zeitzone der Installation. Übernommene Änderungen ohne Zeitpunkt MUST damit erst nach ihrer Anwendung oder ihrem Rückzug erscheinen.

#### Scenario: Früher gemeldet, heute angewendet
- **GIVEN** eine am 2026-12-01 gemeldete und am 2026-12-20 angewendete Änderung
- **WHEN** `/api/depot-changes?changed_since=2026-12-15` abgerufen wird
- **THEN** enthält die Liste diese Änderung

#### Scenario: Älteres Ereignis
- **GIVEN** eine am 2026-12-01 gemeldete und seither unveränderte Änderung
- **WHEN** `/api/depot-changes?changed_since=2026-12-15` abgerufen wird
- **THEN** fehlt diese Änderung

### Requirement: Aufzeichnung stört die Verwaltung nicht
Ein Fehler beim Aufzeichnen SHALL protokolliert werden und MUST das Speichern des Abos nicht verhindern. Wird ein Abo gelöscht, MUST seine Depotänderungen mitgelöscht werden.

#### Scenario: Fehler beim Aufzeichnen
- **GIVEN** das Aufzeichnen schlägt fehl
- **WHEN** das Depot eines Abos geändert wird
- **THEN** ist das neue Depot gespeichert, und das Anwendungsprotokoll enthält den Fehler

#### Scenario: Abo löschen
- **GIVEN** ein Abo mit Depotänderungen
- **WHEN** das Abo im Admin gelöscht wird
- **THEN** gelingt das Löschen, und seine Depotänderungen sind entfernt
