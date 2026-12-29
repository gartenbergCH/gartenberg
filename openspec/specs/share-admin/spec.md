# share-admin Specification

## Purpose

Die Verwaltung kann zu Anteilscheinen Angaben erfassen und in Listen auswerten, die GartenBerg zusätzlich zu juntagrico benötigt.

## Requirements

### Requirement: Flag «Ausgeliehen» am Anteilschein
Das Admin-Formular des Anteilscheins SHALL beim Erfassen und Bearbeiten eine Checkbox «Ausgeliehen» anbieten. Ein Anteilschein ohne gesetztes Flag, auch ein vor der Einführung erfasster, MUST als nicht ausgeliehen gelten.

#### Scenario: Flag setzen
- **GIVEN** ein nicht ausgeliehener Anteilschein
- **WHEN** «Ausgeliehen» angewählt und gespeichert wird
- **THEN** ist die Checkbox beim erneuten Öffnen gesetzt

#### Scenario: Flag entfernen
- **GIVEN** ein ausgeliehener Anteilschein
- **WHEN** «Ausgeliehen» abgewählt und gespeichert wird
- **THEN** ist die Checkbox beim erneuten Öffnen nicht gesetzt

#### Scenario: Beim Erfassen setzen
- **WHEN** ein neuer Anteilschein mit angewähltem «Ausgeliehen» gespeichert wird
- **THEN** ist er als ausgeliehen erfasst

#### Scenario: Bestehender Anteilschein
- **GIVEN** ein Anteilschein, für den das Flag nie erfasst wurde
- **WHEN** sein Admin-Formular geöffnet wird
- **THEN** ist die Checkbox sichtbar und nicht gesetzt

### Requirement: Berechtigung für das Flag
Das Flag «Ausgeliehen» SHALL den Rechten am Anteilschein folgen: Wer den Anteilschein bearbeiten darf, MUST das Flag ändern können, wer ihn nur ansehen darf, MUST es sehen, aber nicht ändern können. Ein eigenes Recht MUST nicht nötig sein.

#### Scenario: Recht zum Bearbeiten
- **GIVEN** eine Person im Admin, die nur das Recht «Anteilschein ändern» hat
- **WHEN** sie das Flag setzt und speichert
- **THEN** ist der Anteilschein als ausgeliehen erfasst

#### Scenario: Recht zum Ansehen
- **GIVEN** eine Person im Admin, die nur das Recht «Anteilschein ansehen» hat
- **WHEN** sie einen ausgeliehenen Anteilschein öffnet
- **THEN** sieht sie das Flag schreibgeschützt

#### Scenario: Recht zum Ansehen, Flag nie erfasst
- **GIVEN** eine Person im Admin, die nur das Recht «Anteilschein ansehen» hat
- **WHEN** sie einen Anteilschein öffnet, für den das Flag nie erfasst wurde
- **THEN** sieht sie schreibgeschützt, dass er nicht ausgeliehen ist

### Requirement: Spalte «Ausgeliehen» in den Listen der aktiven und gekündigten Anteilscheine
Die Listen «Aktive Anteilscheine» und «Gekündigte Anteilscheine» SHALL je eine Spalte «Ausgeliehen» mit `ja` oder `nein` enthalten, die wie die übrigen Spalten sortierbar und filterbar ist. Ein nie erfasstes Flag MUST als `nein` erscheinen. Umfang der Listen, bestehende Spalten, Aktionen und Berechtigung MUST unverändert bleiben.

#### Scenario: Werte in der Spalte
- **GIVEN** drei aktive Anteilscheine: einer ausgeliehen, einer mit entferntem Flag und einer ohne je erfasstes Flag
- **WHEN** die Liste «Aktive Anteilscheine» geöffnet wird
- **THEN** steht in der Spalte «Ausgeliehen» `ja`, `nein` und `nein`

#### Scenario: Gekündigte Anteilscheine
- **GIVEN** ein ausgeliehener und ein nicht ausgeliehener Anteilschein, beide bezahlt und gekündigt
- **WHEN** die Liste «Gekündigte Anteilscheine» geöffnet wird
- **THEN** steht in der Spalte «Ausgeliehen» `ja` bzw. `nein`, und Zahlungsdatei und Ausbuchen sind unverändert verfügbar

#### Scenario: Filtern und sortieren
- **GIVEN** eine Liste mit ausgeliehenen und nicht ausgeliehenen Anteilscheinen
- **WHEN** im Filterfeld der Spalte `ja` eingegeben oder nach der Spalte sortiert wird
- **THEN** zeigt der Filter nur die ausgeliehenen, und die Sortierung gruppiert nach `ja` und `nein`

#### Scenario: Andere Listen
- **WHEN** die Liste der unbezahlten oder ehemaligen Anteilscheine oder jene eines Mitglieds geöffnet wird
- **THEN** ist sie unverändert und enthält keine Spalte «Ausgeliehen»

#### Scenario: Keine Abfrage pro Zeile für die Spalte
- **GIVEN** je Liste ein Stand mit einem und einer mit sechs Anteilscheinen
- **WHEN** beide geöffnet werden
- **THEN** löst die Spalte «Ausgeliehen» in beiden Fällen gleich viele Datenbankabfragen aus

### Requirement: Flag ohne Wirkung auf Abläufe
Das Flag «Ausgeliehen» SHALL Status, Kündigung, Rückzahlung und Löschen des Anteilscheins nicht beeinflussen.

#### Scenario: Kündigung und Rückzahlung
- **GIVEN** ein bezahlter, ausgeliehener Anteilschein
- **WHEN** er gekündigt und zurückbezahlt wird
- **THEN** gelingt beides wie ohne Flag, und er bleibt als ausgeliehen erfasst

#### Scenario: Löschen
- **GIVEN** ein ausgeliehener Anteilschein
- **WHEN** er gelöscht wird
- **THEN** gelingt das Löschen ohne vorheriges Entfernen des Flags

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
