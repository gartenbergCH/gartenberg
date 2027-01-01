# Spec Delta

## ADDED Requirements

### Requirement: Stündliche Ausführung
Das System SHALL jede stündliche Aufgabe einmal pro Stunde ausführen, beim ersten Auslösen in dieser Stunde, rund um die Uhr. Verpasste Stunden MUST NOT nachgeholt werden. Nach einem Fehler MUST sie in der nächsten Stunde wieder laufen. Das Protokoll MUST zu einem solchen Lauf Tag und Stunde nennen.

#### Scenario: Jede Stunde
- **WHEN** um 13:17, 14:17 und 15:17 ausgelöst wird
- **THEN** läuft die Aufgabe dreimal

#### Scenario: Ausfall
- **GIVEN** zwischen 10 und 13 Uhr wurde nie ausgelöst
- **WHEN** um 13:17 ausgelöst wird
- **THEN** läuft die Aufgabe genau einmal

#### Scenario: Nach einem Fehler
- **GIVEN** die Aufgabe ist um 13:17 fehlgeschlagen
- **WHEN** um 14:17 ausgelöst wird
- **THEN** läuft sie wieder

### Requirement: Fehlermail einer stündlichen Aufgabe
Schlägt eine stündliche Aufgabe mehrmals hintereinander automatisch fehl, SHALL nur beim ersten Mal eine Fehlermail hinausgehen. Nach einem erfolgreichen automatischen Lauf MUST der nächste Fehler wieder gemeldet werden. Im Protokoll MUST jeder Fehler stehen.

#### Scenario: Dauerhafte Störung
- **GIVEN** eine stündliche Aufgabe schlägt von 9 bis 16 Uhr bei jedem Lauf fehl
- **WHEN** der Lauf um 16 Uhr zu Ende ist
- **THEN** ging eine Fehlermail hinaus, und das Protokoll zeigt alle fehlgeschlagenen Läufe

#### Scenario: Erneuter Fehler
- **GIVEN** nach einem gemeldeten Fehler war ein Lauf erfolgreich
- **WHEN** die Aufgabe wieder fehlschlägt
- **THEN** geht wieder eine Fehlermail hinaus

## MODIFIED Requirements

### Requirement: Kein doppelter Lauf
Eine Aufgabe MUST pro Fälligkeit (Stunde, Tag, Woche oder Monat) höchstens einmal automatisch laufen, auch bei gleichzeitigem Auslösen, nach einem Fehler oder nach einem Abbruch.

#### Scenario: Gleichzeitiges Auslösen
- **WHEN** zweimal gleichzeitig ausgelöst wird
- **THEN** läuft jede fällige Aufgabe nur einmal

#### Scenario: Nach einem Fehler
- **GIVEN** die Aufgabe ist um 06:17 fehlgeschlagen
- **WHEN** um 07:17 ausgelöst wird
- **THEN** läuft sie nicht erneut, sondern erst am nächsten Tag

#### Scenario: Wöchentliche Aufgabe nach einem Fehler
- **GIVEN** eine wöchentliche Aufgabe ist am Montag fehlgeschlagen
- **WHEN** am Dienstag ausgelöst wird
- **THEN** läuft sie nicht erneut, sondern erst am nächsten Montag oder von Hand

#### Scenario: Stündliche Aufgabe
- **GIVEN** eine stündliche Aufgabe lief um 14:17
- **WHEN** um 14:40 und um 15:17 ausgelöst wird
- **THEN** läuft sie nur um 15:17
