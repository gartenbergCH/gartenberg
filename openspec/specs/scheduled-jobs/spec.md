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
Schlägt eine Aufgabe fehl, SHALL das System eine Mail mit Aufgabe, Zeitpunkt, Fehlergrund und Link auf den Protokolleintrag an die dafür zuständigen Personen senden. Lässt sich die Mail nicht versenden, MUST der Lauf im Protokoll trotzdem als fehlgeschlagen stehen.

#### Scenario: Depot fehlt
- **GIVEN** das Depot Aarau Telli wurde umbenannt, und niemand hat die Berechtigung
- **WHEN** die Tellidepot-Meldung läuft
- **THEN** geht genau eine Mail mit diesem Grund an die allgemeine Kontaktadresse

#### Scenario: Mailserver nicht erreichbar
- **WHEN** eine Aufgabe fehlschlägt und auch die Fehlermeldung nicht versendet werden kann
- **THEN** steht der Lauf mit seinem ursprünglichen Fehlergrund als fehlgeschlagen im Protokoll

### Requirement: Auslösen von Hand
Eine einzelne Aufgabe SHALL sich über die Kommandozeile und in der Datenverwaltung sofort starten lassen, unabhängig von Startstunde und früheren Läufen. Ein solcher Lauf MUST im Protokoll als von Hand ausgelöst erkennbar sein und MUST NOT den automatischen Lauf ersetzen.

#### Scenario: Vor dem automatischen Lauf
- **GIVEN** die Aufgabe wurde um 05:00 von Hand gestartet
- **WHEN** um 06:17 ausgelöst wird
- **THEN** läuft sie auch automatisch, und das Protokoll zeigt beide Läufe

#### Scenario: Unbekannte Aufgabe
- **WHEN** ein unbekannter Name angegeben wird
- **THEN** bricht das Kommando mit einem Fehler ab, der die vorhandenen Aufgaben nennt

### Requirement: Empfänger der Fehlermeldung
Die Fehlermeldung SHALL an jedes aktive Mitglied gehen, dem «Fehlermeldungen der Aufgaben erhalten» am Benutzer oder über eine Gruppe zugewiesen ist, je Person eine eigene Mail. Superuser ohne Zuweisung sowie deaktivierte Mitglieder und Benutzerkonten MUST NOT eine Mail erhalten. Gibt es keine solche Person, MUST die Meldung an die allgemeine Kontaktadresse gehen.

#### Scenario: Zuständige zugewiesen
- **GIVEN** Anna hat die Berechtigung am Benutzer, Beat über eine Gruppe, ein Superuser hat keine Zuweisung
- **WHEN** eine Aufgabe fehlschlägt
- **THEN** erhalten Anna und Beat je eine Mail, der Superuser und die allgemeine Kontaktadresse keine

#### Scenario: Niemand mehr zuständig
- **GIVEN** das Benutzerkonto der einzigen zugewiesenen Person ist deaktiviert
- **WHEN** eine Aufgabe fehlschlägt
- **THEN** geht die Mail an die allgemeine Kontaktadresse

### Requirement: Start in der Datenverwaltung
Die Übersicht der Aufgabenläufe SHALL jede Aufgabe mit einem Knopf zum sofortigen Start anbieten, genau dann, wenn die Person die Berechtigung «Aufgaben starten» hat. Der Start MUST dieselbe Berechtigung verlangen und sofort zum neuen Lauf führen, ohne auf dessen Ende zu warten. Der Ablauf MUST die Id des Mitglieds nennen, das gestartet hat, ohne Mitglied die Id des Benutzerkontos.

#### Scenario: Aufgabe starten
- **GIVEN** Anna darf Aufgabenläufe ansehen und Aufgaben starten
- **WHEN** sie den Abgleich startet, der eine Minute dauert
- **THEN** sieht sie sofort den Lauf mit Status «läuft» und nach dem Ende beim Neuladen Ergebnis und Ablauf
- **AND** der Ablauf nennt die Id von Anna

#### Scenario: Nur ansehen
- **WHEN** eine Person ohne die Berechtigung «Aufgaben starten» die Übersicht öffnet oder einen Start absendet
- **THEN** fehlen die Knöpfe, und der Start wird verweigert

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

### Requirement: Vorschau einer Aufgabe
Bietet eine Aufgabe eine Vorschau an, SHALL sie sich wie die Aufgabe selbst starten lassen, mit derselben Berechtigung. Sie MUST im Protokoll als Vorschau erkennbar sein und MUST NOT den automatischen Lauf ersetzen.

#### Scenario: Vorschau vor dem automatischen Lauf
- **GIVEN** die Vorschau des Abgleichs lief um 05:00
- **WHEN** um 06:17 ausgelöst wird
- **THEN** läuft der Abgleich, und das Protokoll zeigt beide Läufe, den ersten als Vorschau

#### Scenario: Aufgabe ohne Vorschau
- **WHEN** eine berechtigte Person die Übersicht öffnet
- **THEN** hat die Tellidepot-Meldung einen Startknopf, aber keine Vorschau

### Requirement: Ablauf im Protokoll
Das Protokoll SHALL zu jedem Lauf den Ablauf zeigen: Zeilen mit Uhrzeit, die eine Aufgabe unterwegs festhält. Eine Zeile MUST sofort gespeichert werden und auch nach einem Fehler oder Abbruch erhalten bleiben. Er MUST NOT Namen, E-Mail-Adressen oder Telefonnummern enthalten; Personen werden mit einer Id genannt.

#### Scenario: Ablauf ansehen
- **GIVEN** ein Lauf hat drei Zeilen festgehalten
- **WHEN** eine Person mit Berechtigung den Lauf in der Datenverwaltung öffnet
- **THEN** sieht sie die drei Zeilen mit Uhrzeit in ihrer Reihenfolge

#### Scenario: Fehler unterwegs
- **GIVEN** eine Aufgabe hält zwei Zeilen fest und schlägt dann fehl
- **WHEN** der Lauf geöffnet wird
- **THEN** zeigt er beide Zeilen und den Fehlergrund
- **AND** die Fehlermail enthält den Grund und den Link auf den Lauf

#### Scenario: Abgebrochener Prozess
- **WHEN** der Prozess nach der zweiten Zeile beendet wird
- **THEN** steht der Lauf auf «läuft» und zeigt beide Zeilen

#### Scenario: Frühere Läufe
- **WHEN** ein Lauf von vor der Einführung des Ablaufs geöffnet wird
- **THEN** ist er mit leerem Ablauf weiterhin einsehbar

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
