# Spec Delta

## MODIFIED Requirements

### Requirement: Auslösen von Hand
Eine einzelne Aufgabe SHALL sich über die Kommandozeile und in der Datenverwaltung sofort starten lassen, unabhängig von Startstunde und früheren Läufen des Tages. Ein solcher Lauf MUST im Protokoll als von Hand ausgelöst erkennbar sein und MUST NOT den automatischen Lauf ersetzen.

#### Scenario: Vor dem automatischen Lauf
- **GIVEN** die Aufgabe wurde um 05:00 von Hand gestartet
- **WHEN** um 06:17 ausgelöst wird
- **THEN** läuft sie auch automatisch, und das Protokoll zeigt beide Läufe

#### Scenario: Unbekannte Aufgabe
- **WHEN** ein unbekannter Name angegeben wird
- **THEN** bricht das Kommando mit einem Fehler ab, der die vorhandenen Aufgaben nennt

### Requirement: Fehlermeldung
Schlägt eine Aufgabe fehl, SHALL das System eine Mail mit Aufgabe, Zeitpunkt, Fehlergrund und Link auf den Protokolleintrag an die dafür zuständigen Personen senden. Lässt sich die Mail nicht versenden, MUST der Lauf im Protokoll trotzdem als fehlgeschlagen stehen.

#### Scenario: Depot fehlt
- **GIVEN** das Depot Aarau Telli wurde umbenannt, und niemand hat die Berechtigung
- **WHEN** die Tellidepot-Meldung läuft
- **THEN** geht genau eine Mail mit diesem Grund an die allgemeine Kontaktadresse

#### Scenario: Mailserver nicht erreichbar
- **WHEN** eine Aufgabe fehlschlägt und auch die Fehlermeldung nicht versendet werden kann
- **THEN** steht der Lauf mit seinem ursprünglichen Fehlergrund als fehlgeschlagen im Protokoll

## ADDED Requirements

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
Dieselbe Aufgabe MUST NOT zweimal gleichzeitig laufen, auch nicht als Vorschau. Ein Start von Hand während eines Laufs SHALL mit einem Hinweis abgewiesen werden; ein automatischer Lauf MUST in diesem Fall beim nächsten Auslösen desselben Tages nachgeholt werden. Ein Lauf, der nach einer Stunde noch auf «läuft» steht, MUST beim nächsten Start als abgebrochen und fehlgeschlagen gelten und ihn nicht verhindern.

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
