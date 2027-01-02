# business-year-report Specification

## Purpose

Die für Finanzen zuständigen Personen erfahren, wenn das laufende Geschäftsjahr noch nicht angelegt ist, bevor es beim Erstellen der Rechnungen fehlt.

## Requirements

### Requirement: Meldung des fehlenden Geschäftsjahrs
Das System SHALL montags ab 6 Uhr melden, wenn kein angelegtes Geschäftsjahr das heutige Datum abdeckt, Beginn und Ende eingeschlossen. Der Name des Geschäftsjahrs ist unerheblich. Deckt eines das Datum ab, MUST NOT eine Mail versendet werden. Empfänger sind die Personen mit «Meldung eines fehlenden Geschäftsjahrs erhalten».

#### Scenario: Neues Jahr nicht angelegt
- **GIVEN** nur das Geschäftsjahr 1.1.2026 bis 31.12.2026 ist angelegt
- **WHEN** die Meldung am Montag, 4.1.2027 läuft
- **THEN** geht an jede zugewiesene Person eine Mail

#### Scenario: Letzter und erster Tag
- **GIVEN** nur das Geschäftsjahr 1.1.2026 bis 31.12.2026 ist angelegt
- **WHEN** die Meldung am 1.1.2026, am 31.12.2026 und am 1.1.2027 von Hand gestartet wird
- **THEN** geht nur am 1.1.2027 eine Mail hinaus

#### Scenario: Nur das kommende Jahr angelegt
- **GIVEN** nur das Geschäftsjahr 1.1.2028 bis 31.12.2028 ist angelegt
- **WHEN** die Meldung am 4.1.2027 läuft
- **THEN** geht eine Mail hinaus

#### Scenario: Noch gar kein Geschäftsjahr
- **WHEN** die Meldung läuft und kein Geschäftsjahr angelegt ist
- **THEN** geht eine Mail hinaus

#### Scenario: Bis zum Anlegen
- **GIVEN** das fehlende Geschäftsjahr wurde gemeldet
- **WHEN** es am nächsten Montag noch fehlt und vor dem übernächsten angelegt wird
- **THEN** geht am nächsten Montag wieder eine Mail hinaus und am übernächsten keine

#### Scenario: Superuser ohne Zuweisung
- **GIVEN** ein Superuser, dem die Berechtigung nicht zugewiesen ist
- **WHEN** das Geschäftsjahr fehlt
- **THEN** erhält er keine Mail

### Requirement: Angaben zum fehlenden Geschäftsjahr
Die Mail SHALL Beginn und Ende des laufenden Geschäftsjahrs gemäss dem eingestellten Jahresbeginn nennen und auf das Formular zum Anlegen eines Geschäftsjahrs in der Datenverwaltung verlinken.

#### Scenario: Zeitraum und Link
- **GIVEN** das Geschäftsjahr beginnt am 1. Januar
- **WHEN** das fehlende Geschäftsjahr am 4.1.2027 gemeldet wird
- **THEN** nennt die Mail 01.01.2027 und 31.12.2027
- **AND** der Link öffnet das Formular für ein neues Geschäftsjahr

### Requirement: Protokoll zum Geschäftsjahr
Das Ergebnis im Protokoll SHALL nennen, ob das laufende Geschäftsjahr fehlt, und in diesem Fall die Anzahl der Empfänger. Namen und E-Mail-Adressen MUST in Ergebnis und Ablauf fehlen.

#### Scenario: Geschäftsjahr fehlt
- **WHEN** das fehlende Geschäftsjahr an zwei Personen gemeldet wurde
- **THEN** nennt das Ergebnis den Beginn des fehlenden Geschäftsjahrs und zwei Empfänger

#### Scenario: Geschäftsjahr angelegt
- **WHEN** die Meldung läuft und das laufende Geschäftsjahr angelegt ist
- **THEN** ist der Lauf erfolgreich, und das Ergebnis hält fest, dass nichts zu melden ist
