# Spec Delta

## ADDED Requirements

### Requirement: Wöchentliche Ausführung
Das System SHALL jede wöchentliche Aufgabe einmal pro Kalenderwoche ausführen, beim ersten Auslösen ab Montag zu ihrer Startstunde in Schweizer Zeit. Fällt das Auslösen aus, MUST die Aufgabe beim nächsten Auslösen derselben Woche laufen. Verpasste Vorwochen MUST NOT nachgeholt werden.

#### Scenario: Am Montag
- **GIVEN** eine wöchentliche Aufgabe mit Startstunde 6
- **WHEN** am Montag um 05:17 und 06:17 und am Dienstag um 06:17 ausgelöst wird
- **THEN** läuft sie nur am Montag um 06:17

#### Scenario: Montag ausgefallen
- **GIVEN** am Montag wurde nie ausgelöst
- **WHEN** am Dienstag um 00:17 ausgelöst wird
- **THEN** läuft die Aufgabe, und das Protokoll nennt als Tag den Montag

#### Scenario: Ganze Woche ausgefallen
- **GIVEN** letzte Woche wurde nie ausgelöst
- **WHEN** am Montag um 05:17 und 06:17 ausgelöst wird
- **THEN** läuft die Aufgabe genau einmal, um 06:17

### Requirement: Monatliche Ausführung
Das System SHALL jede monatliche Aufgabe einmal pro Kalendermonat ausführen, beim ersten Auslösen ab dem 1. zu ihrer Startstunde in Schweizer Zeit. Fällt das Auslösen aus, MUST die Aufgabe beim nächsten Auslösen desselben Monats laufen. Verpasste Vormonate MUST NOT nachgeholt werden.

#### Scenario: Am Ersten
- **GIVEN** eine monatliche Aufgabe mit Startstunde 6
- **WHEN** am 1.2. um 05:17 und 06:17 und am 2.2. um 06:17 ausgelöst wird
- **THEN** läuft sie nur am 1.2. um 06:17

#### Scenario: Erster ausgefallen
- **GIVEN** am 1.2. wurde nie ausgelöst
- **WHEN** am 2.2. ausgelöst wird
- **THEN** läuft die Aufgabe, und das Protokoll nennt als Tag den 1.2.

### Requirement: Empfänger einer Meldung
Eine Meldung mit eigener Berechtigung SHALL an jedes aktive Mitglied gehen, dem diese am Benutzer oder über eine Gruppe zugewiesen ist, je Person eine eigene Mail. Superuser ohne Zuweisung sowie deaktivierte Mitglieder und Benutzerkonten MUST NOT eine Mail erhalten. Ist niemand zugewiesen, MUST der Lauf ohne Mail erfolgreich sein und das Ergebnis die Berechtigung nennen.

#### Scenario: Zugewiesene Personen
- **GIVEN** Anna hat die Berechtigung am Benutzer, Beat über eine Gruppe
- **WHEN** es etwas zu melden gibt
- **THEN** erhalten beide je eine Mail

#### Scenario: Superuser
- **GIVEN** zwei Superuser, nur einem ist die Berechtigung zugewiesen
- **WHEN** es etwas zu melden gibt
- **THEN** erhält nur dieser eine Mail

#### Scenario: Berechtigung einer anderen Meldung
- **GIVEN** Carla ist nur die Meldung unbezahlter Rechnungen zugewiesen
- **WHEN** es unbezahlte Anteilscheine und unbezahlte Rechnungen zu melden gibt
- **THEN** erhält sie nur die Mail zu den Rechnungen

#### Scenario: Niemand zugewiesen
- **WHEN** es etwas zu melden gibt und niemand die Berechtigung hat
- **THEN** wird keine Mail versendet, der Lauf ist erfolgreich, und das Ergebnis nennt die fehlende Zuweisung

## MODIFIED Requirements

### Requirement: Kein doppelter Lauf
Eine Aufgabe MUST pro Fälligkeit (Tag, Woche oder Monat) höchstens einmal automatisch laufen, auch bei gleichzeitigem Auslösen, nach einem Fehler oder nach einem Abbruch.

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

### Requirement: Nie gleichzeitig
Dieselbe Aufgabe MUST NOT zweimal gleichzeitig laufen, auch nicht als Vorschau. Ein Start von Hand während eines Laufs SHALL mit einem Hinweis abgewiesen werden; ein automatischer Lauf MUST in diesem Fall beim nächsten Auslösen derselben Fälligkeit nachgeholt werden. Ein Lauf, der nach einer Stunde noch auf «läuft» steht, MUST beim nächsten Start als abgebrochen und fehlgeschlagen gelten und ihn nicht verhindern.

#### Scenario: Doppelt geklickt
- **GIVEN** der Abgleich läuft
- **WHEN** er nochmals gestartet wird
- **THEN** erscheint ein Hinweis, und es entsteht kein zweiter Lauf

#### Scenario: Automatischer Lauf währenddessen
- **GIVEN** der Abgleich wurde um 06:16 von Hand gestartet und läuft um 06:17 noch
- **WHEN** um 06:17 und 07:17 ausgelöst wird
- **THEN** läuft er automatisch um 07:17

#### Scenario: Abgebrochener Lauf
- **GIVEN** ein Lauf steht seit gestern auf «läuft», weil ein Deployment ihn beendet hat
- **WHEN** die Aufgabe wieder startet
- **THEN** läuft sie, und der frühere Lauf steht als fehlgeschlagen im Protokoll

### Requirement: Auslösen von Hand
Eine einzelne Aufgabe SHALL sich über die Kommandozeile und in der Datenverwaltung sofort starten lassen, unabhängig von Startstunde und früheren Läufen. Ein solcher Lauf MUST im Protokoll als von Hand ausgelöst erkennbar sein und MUST NOT den automatischen Lauf ersetzen.

#### Scenario: Vor dem automatischen Lauf
- **GIVEN** die Aufgabe wurde um 05:00 von Hand gestartet
- **WHEN** um 06:17 ausgelöst wird
- **THEN** läuft sie auch automatisch, und das Protokoll zeigt beide Läufe

#### Scenario: Unbekannte Aufgabe
- **WHEN** ein unbekannter Name angegeben wird
- **THEN** bricht das Kommando mit einem Fehler ab, der die vorhandenen Aufgaben nennt
