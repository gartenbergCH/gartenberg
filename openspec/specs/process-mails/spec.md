# process-mails Specification

## Purpose

Mails an Mitglieder entstehen direkt aus einem Prozessschritt, aus einer Vorlage, die sich ohne Programmierung pflegen lässt, und bleiben am Prozess nachvollziehbar.

## Requirements

### Requirement: Vorlagen in der Datenverwaltung
Für jede Mail, die eine Prozessart vorsieht, SHALL die Datenverwaltung genau eine Vorlage mit Betreff und Text führen, erkennbar an Prozessart und Bezeichnung. Vorlagen ohne Text MUST erkennbar sein. Ansehen und Ändern MUST die üblichen Rechte der Datenverwaltung verlangen.

#### Scenario: Neue Prozessart
- **WHEN** eine Prozessart mit zwei Mails hinzukommt
- **THEN** stehen zwei leere, als unvollständig erkennbare Vorlagen bereit, bestehende sind unverändert

#### Scenario: Mail entfällt
- **GIVEN** eine Prozessart sieht eine Mail nicht mehr vor
- **WHEN** die Liste geöffnet wird
- **THEN** ist die Vorlage als nicht mehr verwendet erkennbar und lässt sich löschen, andere nicht

### Requirement: Grafischer Editor
Der Text einer Vorlage SHALL sich grafisch bearbeiten lassen, mit fett, kursiv, Ausrichtung, Listen und Links, ohne HTML-Kenntnisse. Nicht vorgesehene Inhalte wie Skripte MUST beim Speichern und vor dem Versand entfernt werden.

#### Scenario: Formatierter Text
- **WHEN** ein fetter Satz und ein Link gespeichert werden
- **THEN** zeigt der Editor beides beim nächsten Öffnen gleich

#### Scenario: Eingefügtes Skript
- **WHEN** der Text ein Skript enthält
- **THEN** ist es nach dem Speichern entfernt

### Requirement: Variablen
Betreff und Text SHALL Variablen der Form `{{ Vorname }}` enthalten können. Die Vorlage MUST die verfügbaren Variablen mit Erklärung auflisten: Vorname, Nachname, Absender und die der Prozessart. Eine unbekannte Variable MUST beim Speichern mit ihrem Namen abgewiesen werden. Gross- und Kleinschreibung MUST keine Rolle spielen.

#### Scenario: Tippfehler
- **WHEN** eine Vorlage `{{ Vornmae }}` enthält
- **THEN** lässt sie sich nicht speichern, und die Meldung nennt `Vornmae`

#### Scenario: Verfügbare Variablen
- **WHEN** die Vorlage einer Prozessart mit der Variable «Kündigungsdatum» geöffnet wird
- **THEN** steht sie mit Erklärung in der Liste

### Requirement: Beilagen einer Vorlage
Zu einer Vorlage SHALL sich in der Datenverwaltung keine, eine oder mehrere Dateien hinterlegen, herunterladen und entfernen lassen, mit denselben Rechten wie die Vorlage. Dateiname und Grösse MUST ersichtlich sein. Der Dateiname MUST beim Empfänger gleich lauten.

#### Scenario: Zwei Beilagen
- **WHEN** zur Willkommensmail zwei PDF hinterlegt werden
- **THEN** zeigt die Vorlage beide mit Name und Grösse

#### Scenario: Beilage ersetzen
- **GIVEN** eine Mail wurde mit dem Merkblatt 2026 versendet
- **WHEN** es an der Vorlage durch das Merkblatt 2027 ersetzt wird
- **THEN** geht die nächste Mail mit dem neuen hinaus, und der frühere Versand nennt weiterhin das alte

### Requirement: Zulässige Beilagen
Als Beilage SHALL nur eine nicht leere Datei vom Typ PDF, PNG oder JPEG angenommen werden, deren Inhalt zur Endung passt. Alle Beilagen einer Vorlage MUST zusammen höchstens 10 MB gross sein. Sonst MUST die Datei mit Name und Grund abgewiesen werden.

#### Scenario: Falscher Inhalt
- **WHEN** eine in `.pdf` umbenannte Programmdatei hochgeladen wird
- **THEN** wird sie abgewiesen, und die Vorlage ist unverändert

#### Scenario: Zusammen zu gross
- **GIVEN** eine Vorlage mit 8 MB Beilagen
- **WHEN** eine Datei mit 3 MB dazukommt
- **THEN** wird sie abgewiesen, und die Meldung nennt die Grenze

### Requirement: Mail vorbereiten
An einem offenen Schritt mit Mail SHALL die Seite Empfänger, Betreff und Text aus der Vorlage zeigen, die Variablen mit den aktuellen Werten ersetzt. Betreff und Text MUST sich vor dem Versand im selben Editor anpassen lassen, ohne die Vorlage zu ändern. Empfänger MUST die aktuelle Adresse des Mitglieds und nicht änderbar sein.

#### Scenario: Ausgefüllt
- **GIVEN** die Vorlage beginnt mit «Hallo {{ Vorname }}»
- **WHEN** Beat die Mail an Anna öffnet
- **THEN** steht dort «Hallo Anna»

#### Scenario: Wert mit Sonderzeichen
- **WHEN** der Wert einer Variable `<b>` enthält
- **THEN** erscheint er in der Mail wörtlich

#### Scenario: Leere Vorlage
- **WHEN** die Vorlage noch keinen Text hat
- **THEN** sind die Felder leer und ausfüllbar, mit einem Hinweis auf die fehlende Vorlage

### Requirement: Beilagen beim Versand
Jede Mail SHALL alle Beilagen enthalten, die im Moment des Versands an ihrer Vorlage hinterlegt sind. Das Mailformular MUST sie mit Name und Grösse zum Herunterladen zeigen und MUST NOT eine Auswahl oder weitere Dateien anbieten.

#### Scenario: Zwei Beilagen an der Vorlage
- **WHEN** die Mail versendet wird
- **THEN** hat sie beide als Anhang

#### Scenario: Ohne Beilagen
- **WHEN** die Vorlage keine Beilagen hat
- **THEN** geht die Mail ohne Anhang hinaus

#### Scenario: Ohne Zugriff
- **WHEN** jemand ohne Zugriff auf Prozesse und Vorlagen die Adresse einer Beilage aufruft
- **THEN** wird der Zugriff verweigert

### Requirement: Keine unvollständigen Mails
Eine Mail ohne Betreff oder Text oder mit einer nicht ersetzten Variable SHALL abgewiesen werden. Die Meldung MUST die Variable nennen und die Eingabe MUST erhalten bleiben.

#### Scenario: Wert fehlt
- **GIVEN** das Beendigungsdatum ist noch nicht gesetzt
- **WHEN** die Mail mit `{{ Beendigungsdatum }}` abgesendet wird
- **THEN** geht sie nicht hinaus, und die Seite nennt die Variable

#### Scenario: Von Hand ersetzt
- **WHEN** die Variable im Text durch ein Datum ersetzt und abgesendet wird
- **THEN** geht die Mail hinaus

### Requirement: Versand
Die Mail SHALL an das Mitglied des Prozesses gehen, formatiert und als reiner Text, mit der allgemeinen Kontaktadresse als Absender und der üblichen Signatur. Ist das Mitglied gelöscht oder fehlt ihm eine Adresse, MUST die Seite statt des Formulars den Grund zeigen.

#### Scenario: Formatierte Mail
- **WHEN** eine Mail mit Liste und Link versendet wird
- **THEN** zeigt sie ein Mailprogramm formatiert, und die Textfassung enthält die Adresse des Links

### Requirement: Wirkung auf den Schritt
Der Versand SHALL den Schritt als «durch Mail» erledigen oder, wenn die Definition es so vorsieht, offen lassen, etwa bei einer Mahnung. Jeder Versand MUST mit Zeitpunkt, Person, Betreff und Namen der Beilagen am Schritt stehen. Ein Schritt mit Mail MUST sich auch ohne Mail erledigen lassen, sofern er von Hand erledigt werden darf.

#### Scenario: Willkommensmail
- **WHEN** die Mail eines Schritts versendet wird, den sie erledigt
- **THEN** ist er erledigt, und der nächste ist offen

#### Scenario: Zweite Mahnung
- **GIVEN** ein Schritt, den die Mail offen lässt und der 14 Tage nach der letzten Mail fällig ist
- **WHEN** die Mahnung am 1.6. versendet wird
- **THEN** bleibt er offen, zeigt den Versand und ist am 15.6. fällig

### Requirement: Kein falscher oder doppelter Versand
Scheitert der Versand, SHALL der Schritt offen bleiben, ohne Vermerk, mit Meldung und erhaltener Eingabe. Ist der Schritt nicht mehr offen oder ging seit dem Öffnen der Seite bereits eine Mail aus ihm hinaus, MUST NOT eine weitere hinausgehen.

#### Scenario: Mailserver nicht erreichbar
- **WHEN** der Mailserver die Mail nicht annimmt
- **THEN** ist der Schritt offen, und der geschriebene Text steht noch im Formular

#### Scenario: Doppelt geklickt
- **WHEN** dieselbe Mahnung zweimal abgesendet wird
- **THEN** erhält das Mitglied eine Mail, und die Seite weist darauf hin
