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
`GET /api/subscriptions` SHALL die Filter `cancelled_since` (Kündigungsdatum am oder nach dem Datum), `created_since` (Erstellungsdatum am oder nach dem Datum), `not_deactivated_before` (Deaktivierungsdatum leer oder am oder nach dem Datum) und `part_type_name_contains` (mindestens ein Bestandteil, dessen Typname den Text ohne Beachtung der Gross-/Kleinschreibung enthält) unterstützen. Jeder dieser Filter zählt als Filter im Sinne der Filterpflicht.

#### Scenario: Gekündigte Abos
- **GIVEN** ein Abo mit Kündigungsdatum 2026-11-10 und eines mit 2026-10-01 oder ohne Kündigung
- **WHEN** `/api/subscriptions?cancelled_since=2026-11-01` abgerufen wird
- **THEN** enthält die Liste nur das Abo vom 2026-11-10

#### Scenario: Neue Abos
- **GIVEN** ein heute erstelltes und ein früher erstelltes Abo
- **WHEN** `/api/subscriptions?created_since=<heutiges Datum>` abgerufen wird
- **THEN** enthält die Liste nur das heute erstellte Abo

#### Scenario: Noch nicht deaktivierte Abos
- **GIVEN** ein Abo ohne Deaktivierungsdatum, eines mit Deaktivierung am 2026-12-31 und eines mit Deaktivierung am 2026-06-30
- **WHEN** `/api/subscriptions?not_deactivated_before=2026-12-01` abgerufen wird
- **THEN** enthält die Liste die ersten beiden Abos und nicht das dritte

#### Scenario: Probeabos
- **GIVEN** ein Abo mit einem Bestandteil des Typs "Probeabo" und eines nur mit dem Typ "Normal"
- **WHEN** `/api/subscriptions?part_type_name_contains=probe` abgerufen wird
- **THEN** enthält die Liste nur das Abo mit dem Typ "Probeabo"

#### Scenario: Mehrere passende Bestandteile
- **GIVEN** ein Abo mit zwei Bestandteilen, deren Typname "probe" enthält
- **WHEN** `/api/subscriptions?part_type_name_contains=probe` abgerufen wird
- **THEN** erscheint das Abo einmal und `count` ist `1`

#### Scenario: Leerer Typname
- **WHEN** `/api/subscriptions?part_type_name_contains=` abgerufen wird
- **THEN** antwortet die API mit `422`

### Requirement: Filter für Anteilscheine
`GET /api/shares` SHALL die Filter `cancelled_since` (Anteilscheine mit Kündigungsdatum `cancelled_date` am oder nach dem Datum), `not_paid_back_before` (Anteilscheine, deren Rückzahlungsdatum `payback_date` leer ist oder am oder nach dem Datum liegt) und `member_id` (Anteilscheine dieses Mitglieds, auch gekündigte und zurückbezahlte) unterstützen. `not_paid_back_before` und `member_id` zählen als Filter im Sinne der Filterpflicht.

#### Scenario: Gekündigte Anteilscheine
- **GIVEN** ein am 2026-11-10 gekündigter, ein früher gekündigter und ein nicht gekündigter Anteilschein
- **WHEN** `/api/shares?cancelled_since=2026-11-01` abgerufen wird
- **THEN** enthält die Liste nur den am 2026-11-10 gekündigten Anteilschein

#### Scenario: Noch nicht zurückbezahlte Anteilscheine
- **GIVEN** ein Anteilschein ohne Rückzahlung, einer mit Rückzahlung am 2026-12-31 und einer mit Rückzahlung am 2026-06-30
- **WHEN** `/api/shares?not_paid_back_before=2026-12-01` abgerufen wird
- **THEN** enthält die Liste die ersten beiden Anteilscheine und nicht den dritten

#### Scenario: Anteilscheine eines Mitglieds
- **GIVEN** zwei Anteilscheine eines Mitglieds (einer davon zurückbezahlt) und ein Anteilschein eines anderen Mitglieds
- **WHEN** `/api/shares?member_id=<Id des Mitglieds>` abgerufen wird
- **THEN** enthält die Liste beide Anteilscheine dieses Mitglieds und `count` ist `2`

#### Scenario: Mitglied ohne Anteilscheine
- **WHEN** `/api/shares?member_id=<Id eines Mitglieds ohne Anteilschein oder einer unbekannten Id>` abgerufen wird
- **THEN** antwortet die API mit `200`, `items` ist leer und `count` ist `0`

#### Scenario: Kombination mit anderen Filtern
- **GIVEN** zwei Anteilscheine eines Mitglieds, einer am 2026-11-10 gekündigt
- **WHEN** `/api/shares?member_id=<Id>&cancelled_since=2026-11-01` abgerufen wird
- **THEN** enthält die Liste nur den gekündigten Anteilschein dieses Mitglieds

#### Scenario: Ungültige Mitglieds-Id
- **WHEN** `/api/shares?member_id=abc` abgerufen wird
- **THEN** antwortet die API mit `422`

### Requirement: Filter für Rechnungen
`GET /api/bills` SHALL die Filter `paid` (Boolean), `member_id`, `since` (Rechnungsdatum am oder nach dem Datum), `until` (Rechnungsdatum am oder vor dem Datum) und `published` (Boolean: nur zugestellte beziehungsweise nicht zugestellte Rechnungen) unterstützen. `since` und `until` MUST kombinierbar sein und beide den Stichtag einschliessen.

#### Scenario: Offene Rechnungen
- **GIVEN** eine bezahlte und eine offene Rechnung
- **WHEN** `/api/bills?paid=false` abgerufen wird
- **THEN** enthält die Liste nur die offene Rechnung

#### Scenario: Rechnungen eines Mitglieds seit Datum
- **GIVEN** Rechnungen von zwei Mitgliedern, eine davon vor dem Stichtag
- **WHEN** `/api/bills?member_id=<id>&since=<Stichtag>` abgerufen wird
- **THEN** enthält die Liste nur die Rechnungen dieses Mitglieds ab dem Stichtag

#### Scenario: Rechnungen bis Stichtag
- **GIVEN** Rechnungen vom 2026-10-01, 2026-11-01 und 2026-11-20
- **WHEN** `/api/bills?until=2026-11-01` abgerufen wird
- **THEN** enthält die Liste die Rechnungen vom 2026-10-01 und 2026-11-01

#### Scenario: Zugestellte Rechnungen
- **GIVEN** eine zugestellte und eine nicht zugestellte Rechnung
- **WHEN** `/api/bills?published=true` abgerufen wird
- **THEN** enthält die Liste nur die zugestellte Rechnung

#### Scenario: Mahnkandidaten
- **GIVEN** offene Rechnungen: zugestellt vor 40 Tagen, zugestellt vor 10 Tagen, nicht zugestellt vor 40 Tagen; sowie eine bezahlte zugestellte vor 40 Tagen
- **WHEN** `/api/bills?paid=false&published=true&until=<heute minus 30 Tage>` abgerufen wird
- **THEN** enthält die Liste nur die offene, zugestellte Rechnung von vor 40 Tagen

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

### Requirement: Filter für Abos eines Mitglieds
`GET /api/subscriptions` SHALL den Filter `member_id` unterstützen: Abos, in denen das Mitglied Hauptbezüger ist oder eine Mitgliedschaft hat, auch beendete und noch nicht aktivierte. Jedes Abo MUST einmal erscheinen. Der Filter zählt als Filter im Sinne der Filterpflicht und lässt sich mit den anderen Filtern kombinieren.

#### Scenario: Abos eines Mitglieds
- **GIVEN** ein Mitglied als Hauptbezüger eines Abos und als Mitbezüger eines zweiten, dazu ein Abo ohne das Mitglied
- **WHEN** `/api/subscriptions?member_id=<Id>` abgerufen wird
- **THEN** enthält die Liste genau die ersten beiden Abos, jedes einmal

#### Scenario: Einsatz nachholen eines Mitglieds
- **GIVEN** ein Mitglied mit einem Abo mit Bestandteil «Einsatz nachholen» und einem Abo ohne
- **WHEN** `/api/subscriptions?member_id=<Id>&part_type_name_contains=einsatz nachholen` abgerufen wird
- **THEN** enthält die Liste nur das Abo mit dem Bestandteil

#### Scenario: Ungültige Mitglieds-Id
- **WHEN** `/api/subscriptions?member_id=abc` abgerufen wird
- **THEN** antwortet die API mit `422`

### Requirement: Filter für Abos nach Paketname
`GET /api/subscriptions` SHALL den optionalen Filter `part_bundle_name_contains` unterstützen: mindestens ein Bestandteil, dessen Typ zu einem Paket gehört, dessen Name den Text ohne Beachtung der Gross-/Kleinschreibung enthält. Er zählt als Filter im Sinne der Filterpflicht und wird mit den übrigen Filtern mit UND verknüpft. Ein leerer Wert MUST mit `422` abgelehnt werden.

#### Scenario: Nachholeinsatz eines Mitglieds
- **GIVEN** ein Mitglied mit einem Abo, dessen Bestandteil den Typ «1 Einsatz» im Paket «Einsatz nachholen» hat, und ein weiteres Abo ohne dieses Paket
- **WHEN** `/api/subscriptions?member_id=<Mitglied>&part_bundle_name_contains=Einsatz nachholen` abgerufen wird
- **THEN** enthält die Liste nur das Abo mit dem Paket «Einsatz nachholen»

#### Scenario: Gross-/Kleinschreibung und Teilstring
- **WHEN** `/api/subscriptions?part_bundle_name_contains=nachhol` abgerufen wird
- **THEN** enthält die Liste dasselbe Abo wie mit `Einsatz nachholen`

#### Scenario: Mehrere passende Bestandteile
- **GIVEN** ein Abo mit zwei Bestandteilen im Paket «Einsatz nachholen»
- **WHEN** `/api/subscriptions?part_bundle_name_contains=nachholen` abgerufen wird
- **THEN** erscheint das Abo einmal und `count` ist `1`

#### Scenario: Typname-Filter bleibt auf den Typnamen beschränkt
- **GIVEN** ein Bestandteil des Typs «1 Einsatz» im Paket «Einsatz nachholen»
- **WHEN** `/api/subscriptions?part_type_name_contains=nachhol` abgerufen wird
- **THEN** ist die Liste leer

#### Scenario: Leerer Paketname
- **WHEN** `/api/subscriptions?part_bundle_name_contains=` abgerufen wird
- **THEN** antwortet die API mit `422`

### Requirement: Filter für Abos mit offener Änderung der Bestandteile
`GET /api/subscriptions` SHALL den optionalen Filter `open_part_change` unterstützen. Bei `true` MUST die Liste genau die Abos enthalten, die kein `cancellation_date` tragen, mindestens einen Bestandteil mit `cancellation_date` und leerem `deactivation_date` haben und mindestens einen Bestandteil mit leerem `activation_date`, `cancellation_date` und `deactivation_date`.

#### Scenario: Offene Änderung
- **GIVEN** ein Abo ohne Kündigung mit einem gekündigten, nicht deaktivierten Bestandteil und einem Bestandteil ohne alle drei Daten
- **WHEN** `/api/subscriptions?open_part_change=true` abgerufen wird
- **THEN** enthält die Liste das Abo mit allen seinen Bestandteilen, auch den bereits deaktivierten

#### Scenario: Nur wegfallender Bestandteil
- **GIVEN** ein Abo mit einem gekündigten, nicht deaktivierten Bestandteil, aber ohne neuen Bestandteil
- **WHEN** `/api/subscriptions?open_part_change=true` abgerufen wird
- **THEN** fehlt das Abo in der Liste

#### Scenario: Nur neuer Bestandteil
- **GIVEN** ein Abo mit einem Bestandteil ohne alle drei Daten, aber ohne gekündigten, nicht deaktivierten Bestandteil
- **WHEN** `/api/subscriptions?open_part_change=true` abgerufen wird
- **THEN** fehlt das Abo in der Liste

#### Scenario: Bereits deaktivierter gekündigter Bestandteil
- **GIVEN** ein Abo, dessen gekündigter Bestandteil ein `deactivation_date` trägt, und das einen neuen Bestandteil hat
- **WHEN** `/api/subscriptions?open_part_change=true` abgerufen wird
- **THEN** fehlt das Abo in der Liste

#### Scenario: Bestandteil mit Aktivierung zählt nicht als neu
- **GIVEN** ein Abo mit gekündigtem, nicht deaktiviertem Bestandteil und einem weiteren Bestandteil, dessen `activation_date` gesetzt ist (auch in der Zukunft), ohne Kündigung und Deaktivierung
- **WHEN** `/api/subscriptions?open_part_change=true` abgerufen wird
- **THEN** fehlt das Abo in der Liste

#### Scenario: Gekündigtes Abo
- **GIVEN** ein Abo mit `cancellation_date`, das sonst die Bedingungen erfüllt
- **WHEN** `/api/subscriptions?open_part_change=true` abgerufen wird
- **THEN** fehlt das Abo in der Liste

### Requirement: Verknüpfung und Wert des Filters offene Änderung
`open_part_change` SHALL als Filter im Sinne der Filterpflicht zählen und mit den übrigen Filtern und `ids` mit UND verknüpft werden; jedes Abo erscheint einmal mit allen seinen `parts`. Der Wert `false` MUST mit `422` abgelehnt werden.

#### Scenario: Kombination mit ids und not_deactivated_before
- **GIVEN** zwei Abos mit offener Änderung, nur eines davon mit Deaktivierungsdatum vor dem Stichtag
- **WHEN** `/api/subscriptions?open_part_change=true&ids=<beide>&not_deactivated_before=<Stichtag>` abgerufen wird
- **THEN** enthält die Liste nur das Abo ohne frühere Deaktivierung und `count` ist `1`

#### Scenario: Mehrere passende Bestandteile
- **GIVEN** ein Abo mit zwei wegfallenden und zwei neuen Bestandteilen
- **WHEN** `/api/subscriptions?open_part_change=true` abgerufen wird
- **THEN** erscheint das Abo einmal und `count` ist `1`

#### Scenario: Wert false
- **WHEN** `/api/subscriptions?open_part_change=false` abgerufen wird
- **THEN** antwortet die API mit `422`

### Requirement: Filter für noch nicht aktivierte Abos
`GET /api/subscriptions` SHALL den optionalen Filter `not_activated` unterstützen. Bei `true` MUST die Liste genau die Abos enthalten, deren `activation_date`, `cancellation_date` und `deactivation_date` alle leer sind, unabhängig vom Erfassungsdatum. `not_activated=false` MUST mit `422` abgelehnt werden.

#### Scenario: Nicht aktiviertes Abo
- **GIVEN** ein Abo ohne alle drei Daten, ein aktiviertes Abo, ein gekündigtes nicht aktiviertes Abo und ein deaktiviertes Abo
- **WHEN** `/api/subscriptions?not_activated=true` abgerufen wird
- **THEN** enthält die Liste nur das Abo ohne alle drei Daten

#### Scenario: Altes nicht aktiviertes Abo
- **GIVEN** ein vor einem Jahr erfasstes, nicht aktiviertes Abo
- **WHEN** `/api/subscriptions?not_activated=true` abgerufen wird
- **THEN** enthält die Liste das Abo

#### Scenario: Ungültiger Wert
- **WHEN** `/api/subscriptions?not_activated=false` abgerufen wird
- **THEN** antwortet die API mit `422`

### Requirement: Verknüpfung des Filters für noch nicht aktivierte Abos
Der Filter `not_activated` SHALL als Filter im Sinne der Filterpflicht zählen und mit allen übrigen Filtern und `ids` UND-kombinierbar sein. Die Antwort enthält wie immer alle `parts`, `primary_member`, `depot` und `memberships`.

#### Scenario: Kombination mit ids
- **GIVEN** zwei nicht aktivierte Abos
- **WHEN** `/api/subscriptions?not_activated=true&ids=<Id des ersten>` abgerufen wird
- **THEN** enthält die Liste nur das erste Abo
