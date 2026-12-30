# scheduled-jobs Specification

## Purpose

Wiederkehrende Aufgaben laufen in GartenBerg von selbst, zuverlässig und nachvollziehbar, ohne dass für jede neue Aufgabe das Hosting angepasst werden muss.

## Requirements

### Requirement: Tägliche Ausführung
Das System SHALL jede tägliche Aufgabe einmal pro Kalendertag ausführen, beim ersten Auslösen ab ihrer Startstunde in Schweizer Zeit. Fällt das Auslösen zu dieser Stunde aus, MUST die Aufgabe beim nächsten Auslösen desselben Tages laufen. Verpasste Vortage MUST NOT nachgeholt werden.

#### Scenario: Ab der Startstunde
- **GIVEN** eine Aufgabe mit Startstunde 6 und Auslösen jede Stunde um Minute 17
- **WHEN** um 05:17, 06:17 und 07:17 ausgelöst wird
- **THEN** läuft sie nur um 06:17

#### Scenario: Ausfall am Morgen
- **GIVEN** die Anwendung war von 06:00 bis 08:30 nicht erreichbar
- **WHEN** um 09:17 ausgelöst wird
- **THEN** läuft die Aufgabe um 09:17

#### Scenario: Ganzer Tag ausgefallen
- **GIVEN** gestern wurde nie ausgelöst
- **WHEN** heute um 06:17 ausgelöst wird
- **THEN** läuft die Aufgabe genau einmal

#### Scenario: Sommerzeit
- **WHEN** im Sommer und im Winter um 06:17 Schweizer Zeit ausgelöst wird
- **THEN** läuft eine Aufgabe mit Startstunde 6 beide Male

### Requirement: Kein doppelter Lauf
Eine Aufgabe MUST pro Kalendertag höchstens einmal automatisch laufen, auch bei gleichzeitigem Auslösen, nach einem Fehler oder nach einem Abbruch.

#### Scenario: Gleichzeitiges Auslösen
- **WHEN** zweimal gleichzeitig ausgelöst wird
- **THEN** läuft jede fällige Aufgabe nur einmal

#### Scenario: Nach einem Fehler
- **GIVEN** die Aufgabe ist um 06:17 fehlgeschlagen
- **WHEN** um 07:17 ausgelöst wird
- **THEN** läuft sie nicht erneut, sondern erst am nächsten Tag

### Requirement: Einsatz-Erinnerungen bleiben unabhängig
Der Cronjob, der Mitglieder an Einsätze erinnert, SHALL die fälligen Aufgaben auslösen und sich sonst unverändert verhalten. Ein Fehler in einer Aufgabe MUST NOT Erinnerungen verhindern, und ein Fehler beim Erinnern MUST NOT Aufgaben verhindern.

#### Scenario: Aufgabe schlägt fehl
- **GIVEN** ein Einsatz in 24 Stunden und eine fällige Aufgabe, die fehlschlägt
- **WHEN** der Cronjob läuft
- **THEN** erhalten die Angemeldeten ihre Erinnerung

#### Scenario: Erinnern schlägt fehl
- **GIVEN** das Erinnern bricht mit einem Fehler ab
- **WHEN** der Cronjob läuft
- **THEN** laufen die fälligen Aufgaben trotzdem
- **AND** der Cronjob meldet den Fehler wie bisher

### Requirement: Aufgaben sind voneinander unabhängig
Schlägt eine Aufgabe fehl, SHALL das System die übrigen fälligen Aufgaben trotzdem ausführen.

#### Scenario: Erste von zwei Aufgaben schlägt fehl
- **GIVEN** zwei fällige Aufgaben
- **WHEN** die erste fehlschlägt
- **THEN** läuft die zweite trotzdem

### Requirement: Protokoll
Das System SHALL jeden Lauf mit Aufgabe, Tag, Beginn, Ende, Status (läuft, erfolgreich, fehlgeschlagen) und Ergebnis festhalten. Das Protokoll MUST in der Datenverwaltung mit entsprechender Berechtigung einsehbar und nicht änderbar sein. Das Ergebnis einer erfolgreichen Aufgabe MUST NOT Namen, E-Mail-Adressen oder Telefonnummern enthalten. Einträge älter als 90 Tage MUST gelöscht werden.

#### Scenario: Erfolgreicher Lauf
- **WHEN** die Tellidepot-Meldung mit zwei einzutragenden Personen an drei Empfänger ging
- **THEN** steht im Protokoll ein erfolgreicher Lauf mit diesen Anzahlen, ohne Namen

#### Scenario: Lauf ohne Anlass
- **WHEN** eine Aufgabe nichts zu melden hat
- **THEN** steht im Protokoll ein erfolgreicher Lauf mit diesem Ergebnis

#### Scenario: Alte Einträge
- **GIVEN** ein Eintrag von vor 91 Tagen
- **WHEN** die nächste Aufgabe läuft
- **THEN** ist der alte Eintrag gelöscht

### Requirement: Fehlermeldung
Schlägt eine Aufgabe fehl, SHALL das System eine Mail mit Aufgabe, Zeitpunkt, Fehlergrund und Link auf den Protokolleintrag an die allgemeine Kontaktadresse senden. Lässt sich die Mail nicht versenden, MUST der Lauf im Protokoll trotzdem als fehlgeschlagen stehen.

#### Scenario: Depot fehlt
- **GIVEN** das Depot Aarau Telli wurde umbenannt
- **WHEN** die Tellidepot-Meldung läuft
- **THEN** geht genau eine Mail mit diesem Grund an die allgemeine Kontaktadresse

#### Scenario: Mailserver nicht erreichbar
- **WHEN** eine Aufgabe fehlschlägt und auch die Fehlermeldung nicht versendet werden kann
- **THEN** steht der Lauf mit seinem ursprünglichen Fehlergrund als fehlgeschlagen im Protokoll

### Requirement: Auslösen von Hand
Eine einzelne Aufgabe SHALL sich über die Kommandozeile sofort starten lassen, unabhängig von Startstunde und früheren Läufen des Tages. Ein solcher Lauf MUST im Protokoll als von Hand ausgelöst erkennbar sein und MUST NOT den automatischen Lauf ersetzen.

#### Scenario: Vor dem automatischen Lauf
- **GIVEN** die Aufgabe wurde um 05:00 von Hand gestartet
- **WHEN** um 06:17 ausgelöst wird
- **THEN** läuft sie auch automatisch, und das Protokoll zeigt beide Läufe

#### Scenario: Unbekannte Aufgabe
- **WHEN** ein unbekannter Name angegeben wird
- **THEN** bricht das Kommando mit einem Fehler ab, der die vorhandenen Aufgaben nennt
