# Spec Delta

## ADDED Requirements

### Requirement: Spalte «Mitgliedschaftsjahre» in der Liste der aktiven Anteilscheine
Die Liste «Aktive Anteilscheine» SHALL zwischen «Kontakt» und «Bestellt am» eine Spalte «Mitgliedschaftsjahre» enthalten. Sie MUST die Dauer vom Aktivierungsdatum der aktiven Mitgliedschaft der Person bis zum aktuellen Datum in Jahren zeigen, gerundet auf genau eine Nachkommastelle und mit Dezimalpunkt. Umfang der Liste, übrige Spalten, Aktionen und Berechtigung MUST unverändert bleiben.

#### Scenario: Position der Spalte
- **WHEN** die Liste «Aktive Anteilscheine» geöffnet wird
- **THEN** folgen die Spalten «Kontakt», «Mitgliedschaftsjahre» und «Bestellt am» direkt aufeinander

#### Scenario: Dauer mit einer Nachkommastelle
- **GIVEN** eine Person mit aktivem Anteilschein, deren Mitgliedschaft am 12.03.2022 aktiviert wurde
- **WHEN** die Liste am 29.12.2026 geöffnet wird
- **THEN** steht in der Spalte `4.8`

#### Scenario: Aktuelles Datum
- **GIVEN** dieselbe Person mit unveränderter Mitgliedschaft
- **WHEN** die Liste am 12.03.2027 geöffnet wird
- **THEN** steht in der Spalte `5.0`

#### Scenario: Neue Mitgliedschaft
- **GIVEN** eine Person, deren Mitgliedschaft heute aktiviert wurde
- **WHEN** die Liste geöffnet wird
- **THEN** steht in der Spalte `0.0`

#### Scenario: Datum des Anteilscheins ohne Einfluss
- **GIVEN** eine Person mit zwei aktiven Anteilscheinen, die an verschiedenen Tagen bestellt und bezahlt wurden
- **WHEN** die Liste geöffnet wird
- **THEN** zeigen beide Zeilen denselben Wert

### Requirement: Massgebende Mitgliedschaft
Für die Spalte «Mitgliedschaftsjahre» SHALL nur die aktuell aktive Mitgliedschaft zählen. Beendete Mitgliedschaften MUST nicht dazugezählt werden. Hat die Person keine aktive Mitgliedschaft, MUST die Zelle leer sein und der Anteilschein trotzdem in der Liste erscheinen.

#### Scenario: Keine aktive Mitgliedschaft
- **GIVEN** aktive Anteilscheine von drei Personen: ohne Mitgliedschaft, mit beantragter und mit beendeter Mitgliedschaft
- **WHEN** die Liste geöffnet wird
- **THEN** erscheinen alle drei Anteilscheine mit leerer Zelle

#### Scenario: Gekündigt, aber noch aktiv
- **GIVEN** eine Person, deren Mitgliedschaft gekündigt, aber noch nicht deaktiviert ist
- **WHEN** die Liste geöffnet wird
- **THEN** steht in der Spalte die Dauer seit der Aktivierung

#### Scenario: Wiedereintritt
- **GIVEN** eine Person mit einer beendeten und einer später aktivierten, aktiven Mitgliedschaft
- **WHEN** die Liste geöffnet wird
- **THEN** zählt die Spalte nur ab der Aktivierung der aktiven Mitgliedschaft

### Requirement: Mitgliedschaftsjahre auswerten
Die Spalte «Mitgliedschaftsjahre» SHALL wie die übrigen Spalten filterbar und nach Zahlenwert sortierbar sein. Die Zahl der Datenbankabfragen für die Spalte MUST nicht von der Zahl der Anteilscheine abhängen.

#### Scenario: Sortierung nach Zahlenwert
- **GIVEN** aktive Anteilscheine mit den Werten `9.5`, `10.2` und `0.4`
- **WHEN** aufsteigend nach der Spalte sortiert wird
- **THEN** ist die Reihenfolge `0.4`, `9.5`, `10.2`

#### Scenario: Filter
- **GIVEN** aktive Anteilscheine mit den Werten `9.5` und `10.2`
- **WHEN** im Filterfeld der Spalte `10.2` eingegeben wird
- **THEN** zeigt die Liste nur den Anteilschein mit `10.2`

#### Scenario: Keine Abfrage pro Zeile
- **GIVEN** ein Stand mit einem und einer mit sechs aktiven Anteilscheinen verschiedener Personen
- **WHEN** die Liste jeweils geöffnet wird
- **THEN** löst die Spalte in beiden Fällen gleich viele Datenbankabfragen aus

### Requirement: Mitgliedschaftsjahre nur bei aktiven Anteilscheinen
Die Listen der gekündigten, unbezahlten und ehemaligen Anteilscheine sowie jene eines Mitglieds SHALL keine Spalte «Mitgliedschaftsjahre» enthalten.

#### Scenario: Andere Listen
- **WHEN** eine dieser Listen geöffnet wird
- **THEN** ist sie unverändert und enthält keine Spalte «Mitgliedschaftsjahre»
