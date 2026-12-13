# subscription-list-export Specification

## Purpose

Verwaltende können die Übersicht der aktiven Abos als CSV-Datei herunterladen, um sie in Tabellenkalkulationen auszuwerten.

## Requirements

### Requirement: Export-Button auf der Abo-Übersicht
Die Seite `/manage/subscription` SHALL einen Button anzeigen, der den Export der aktiven Abos als CSV-Datei startet.

#### Scenario: Button sichtbar
- **WHEN** eine berechtigte Person `/manage/subscription` öffnet
- **THEN** zeigt die Seite einen Export-Button
- **AND** der Button löst den Download der CSV-Datei aus

### Requirement: Spalten des Exports
Die CSV-Datei MUST die Spalten `AboId`, `Deptname`, `Aktivierungsdatum`, `Vorname`, `Nachname` und `Inhalt` in dieser Reihenfolge enthalten, mit diesen Namen in der Kopfzeile.

#### Scenario: Kopfzeile
- **WHEN** die CSV-Datei exportiert wird
- **THEN** lautet die erste Zeile `AboId;Deptname;Aktivierungsdatum;Vorname;Nachname;Inhalt`

#### Scenario: Werte einer Zeile
- **GIVEN** ein aktives Abo mit Depot "Aarau", Aktivierungsdatum 2026-03-01 und zwei Bestandteilen
- **WHEN** die CSV-Datei exportiert wird
- **THEN** enthält die Zeile die Abo-Id, "Aarau", `2026-03-01`, Vor- und Nachname des Hauptbezügers und die Bestandteile, verbunden mit "; "

### Requirement: Umfang und Zeilenlogik: ein Abo, eine Zeile
Der Export SHALL genau die Abos enthalten, die `/manage/subscription` als aktiv listet, mit genau einer Zeile pro Abo. `Vorname` und `Nachname` MUST die des Hauptbezügers sein.

#### Scenario: Abo mit mehreren Personen
- **GIVEN** ein aktives Abo mit Hauptbezüger und einem weiteren Mitglied
- **WHEN** die CSV-Datei exportiert wird
- **THEN** enthält sie genau eine Zeile für dieses Abo
- **AND** die Zeile zeigt Vor- und Nachname des Hauptbezügers
- **AND** das weitere Mitglied kommt nicht vor

#### Scenario: Abo ohne Hauptbezüger
- **GIVEN** ein aktives Abo ohne Hauptbezüger
- **WHEN** die CSV-Datei exportiert wird
- **THEN** enthält sie eine Zeile für dieses Abo mit leeren Feldern für `Vorname` und `Nachname`

#### Scenario: Nicht aktive Abos
- **GIVEN** ein gekündigtes, abgelaufenes oder noch nicht aktives Abo
- **WHEN** die CSV-Datei exportiert wird
- **THEN** kommt dieses Abo nicht vor

### Requirement: Dateiformat für Excel
Die Datei SHALL als CSV mit Semikolon als Trennzeichen, UTF-8 mit BOM und Dateiname mit Datum (`abos-YYYY-MM-DD.csv`) ausgeliefert werden. Werte, die mit `=`, `+`, `-` oder `@` beginnen, MUST so entschärft werden, dass Excel sie nicht als Formel ausführt.

#### Scenario: Umlaute in Excel
- **WHEN** die Datei in Excel geöffnet wird
- **THEN** werden Umlaute korrekt dargestellt und die Spalten getrennt

#### Scenario: Formel im Namen
- **GIVEN** ein Mitglied, dessen Nachname mit `=` beginnt
- **WHEN** die CSV-Datei exportiert wird
- **THEN** wird der Wert als Text und nicht als Formel interpretiert

### Requirement: Berechtigung
Der Export SHALL nur Personen zugänglich sein, die auch `/manage/subscription` sehen dürfen.

#### Scenario: Ohne Berechtigung
- **GIVEN** ein angemeldetes Mitglied ohne Berechtigung für die Abo-Übersicht
- **WHEN** es die Export-URL aufruft
- **THEN** wird der Zugriff verweigert und keine Daten ausgeliefert

#### Scenario: Nicht angemeldet
- **WHEN** eine nicht angemeldete Person die Export-URL aufruft
- **THEN** wird sie zur Anmeldung umgeleitet
