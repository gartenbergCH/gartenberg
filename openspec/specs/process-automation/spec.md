# process-automation Specification

## Purpose

Prozesse beginnen innert einer Stunde von selbst, wenn ihr Anlass besteht, Zuständige erfahren täglich, was ansteht, und beendete Prozesse verschwinden nach Ablauf der Aufbewahrungsfrist.

## Requirements

### Requirement: Stündliche Aufgabe
Die Aufgabe «Prozesse abgleichen und starten» SHALL stündlich zuerst die laufenden Prozesse abgleichen und dann neue starten. Sie MUST NOT Mails über Prozesse versenden. Das Ergebnis MUST die Anzahlen nennen. Protokoll und Ergebnis MUST NOT Namen, E-Mail-Adressen oder Notizen enthalten.

#### Scenario: Im Lauf des Tages
- **GIVEN** um 13:30 kündigt Anna, und Beats Abo wird aktiviert
- **WHEN** um 14:17 ausgelöst wird
- **THEN** gibt es einen Prozess zu Annas Kündigung, und in Beats Prozess ist «Abo aktivieren» erkannt
- **AND** es ging keine Mail hinaus

#### Scenario: Keine Prozessart vorhanden
- **WHEN** die Aufgabe läuft und keine Prozessart definiert ist
- **THEN** ist der Lauf erfolgreich und ändert nichts

### Requirement: Tägliche Aufgabe
Die Aufgabe «Prozesse melden und aufräumen» SHALL täglich ab 6 Uhr die Meldungen versenden und abgelaufene Prozesse löschen, nach der stündlichen Aufgabe desselben Auslösens. Für das Ergebnis und das Protokoll MUST dasselbe gelten wie bei der stündlichen Aufgabe. Sie MUST auch laufen, wenn die stündliche fehlschlägt.

#### Scenario: Am Morgen
- **GIVEN** um 05:40 entsteht ein neuer Anlass, ein Schritt ist heute fällig, ein Prozess abgelaufen
- **WHEN** um 06:17 ausgelöst wird
- **THEN** sind der neue Prozess und der fällige Schritt gemeldet und der abgelaufene Prozess gelöscht

#### Scenario: Stündliche Aufgabe schlägt fehl
- **WHEN** um 06:17 die stündliche Aufgabe fehlschlägt
- **THEN** gehen die Meldungen trotzdem hinaus

### Requirement: Automatischer Start
Die stündliche Aufgabe SHALL für jeden Anlass, den eine Prozessart meldet, genau einen Prozess starten, auch bei gleichzeitigem Auslösen. Solange ein Prozess zu einem Anlass aufbewahrt wird, MUST NOT ein weiterer entstehen, auch nicht nach Abschluss oder Abbruch. Ein Schritt, der beim Start bereits erfüllt ist, MUST sofort als erkannt gelten.

#### Scenario: Zweiter Lauf
- **GIVEN** zu Annas Kündigung vom 3.5. läuft ein Prozess
- **WHEN** die Aufgabe eine Stunde später läuft
- **THEN** entsteht kein zweiter

#### Scenario: Erneuter Anlass
- **GIVEN** der Prozess zu Annas Kündigung vom 3.5. wurde abgebrochen, weil sie zurückgezogen wurde
- **WHEN** Anna am 1.9. erneut kündigt
- **THEN** startet ein neuer Prozess

### Requirement: Empfänger der Meldungen
Eine Meldung SHALL an die zuständige Person des Prozesses gehen. Zu nicht zugewiesenen Prozessen MUST sie an alle gehen, denen «Meldung nicht zugewiesener Prozesse erhalten» zugewiesen ist, ohne Superuser ohne Zuweisung. Fehlt eine solche Person, MUST der Lauf erfolgreich sein und das Ergebnis die Berechtigung nennen.

#### Scenario: Zugewiesen und nicht zugewiesen
- **GIVEN** je ein fälliger Schritt in einem Prozess von Anna und in einem nicht zugewiesenen, für die Carla zuständig ist
- **WHEN** die Aufgabe läuft
- **THEN** nennt Annas Mail nur den ersten, Carlas Mail nur den zweiten

#### Scenario: Niemand zugewiesen
- **WHEN** es nur zu nicht zugewiesenen Prozessen etwas zu melden gibt und niemand die Berechtigung hat
- **THEN** geht keine Mail hinaus, und das Ergebnis nennt die Berechtigung

### Requirement: Inhalt der Meldung
Je Lauf der täglichen Aufgabe SHALL eine Person höchstens eine Mail erhalten, mit den seit der letzten Meldung gestarteten Prozessen, offenen fälligen Schritten samt Fälligkeit und von selbst abgebrochenen Prozessen samt Grund. Jeder Eintrag MUST Prozessart, Person und einen Link auf den Prozess nennen. Gibt es nichts zu melden, MUST NOT eine Mail hinausgehen.

#### Scenario: Alles in einer Mail
- **GIVEN** für Carla gibt es zwei neue Prozesse und drei fällige Schritte
- **WHEN** die Aufgabe läuft
- **THEN** erhält sie eine Mail mit beiden Abschnitten

#### Scenario: Fällig, aber wartend
- **GIVEN** das Fälligkeitsdatum eines wartenden Schritts ist vorbei
- **WHEN** die Aufgabe läuft
- **THEN** wird er nicht gemeldet

#### Scenario: Von Hand abgebrochen
- **WHEN** Anna einen Prozess mit Begründung abgebrochen hat
- **THEN** wird der Abbruch nicht gemeldet

### Requirement: Wiederholung der Meldungen
Fällige Schritte SHALL täglich gemeldet werden, bis sie erledigt, aufgeschoben oder nicht mehr zutreffend sind. Neue und abgebrochene Prozesse MUST genau einmal gemeldet werden; ging keine Mail hinaus, MUST der nächste Lauf sie wieder melden.

#### Scenario: Versand gescheitert
- **GIVEN** der Mailserver war nicht erreichbar, als ein neuer Prozess zu melden war
- **WHEN** die tägliche Aufgabe am nächsten Tag läuft
- **THEN** meldet sie ihn als neu, und am übernächsten Tag nicht mehr

#### Scenario: Abbruch am Nachmittag
- **GIVEN** ein hinfälliger Prozess wurde stündlich oder beim Öffnen der Übersicht abgebrochen
- **WHEN** die tägliche Aufgabe das nächste Mal läuft
- **THEN** meldet sie den Abbruch

### Requirement: Fehler bleiben begrenzt
Scheitert ein einzelner Prozess, eine Prozessart oder eine Mail, SHALL die jeweilige Aufgabe alles Übrige trotzdem ausführen und danach als fehlgeschlagen gelten. Das Protokoll MUST Prozessart und Id nennen. Ein gescheiterter Prozess MUST unverändert bleiben.

#### Scenario: Ein Prozess scheitert
- **GIVEN** der Abgleich eines von drei Prozessen bricht mit einem Fehler ab
- **WHEN** die stündliche Aufgabe läuft
- **THEN** sind die anderen abgeglichen
- **AND** der Lauf ist fehlgeschlagen und nennt die Id des einen

### Requirement: Nicht auffindbarer Gegenstand
Gibt es Abo, Anteilschein oder Mitglied eines laufenden Prozesses nicht mehr, SHALL der Prozess unverändert weiterlaufen, mit einem Hinweis in der Ansicht und seiner Id im Protokoll. Er MUST sich von Hand abbrechen lassen.

#### Scenario: Abo gelöscht
- **GIVEN** das Abo eines laufenden Prozesses wurde gelöscht
- **WHEN** die Aufgabe läuft
- **THEN** ist der Lauf erfolgreich, und das Protokoll nennt den Prozess

### Requirement: Aufbewahrung
Beendete Prozesse SHALL 24 Monate nach ihrem Ende samt Schritten und Mailvermerken gelöscht werden. Laufende MUST NOT gelöscht werden, egal wie alt.

#### Scenario: Frist abgelaufen
- **GIVEN** ein vor 25 Monaten abgeschlossener, ein vor 23 Monaten abgebrochener und ein seit 30 Monaten laufender Prozess
- **WHEN** die Aufgabe läuft
- **THEN** ist nur der erste gelöscht

### Requirement: Vorschau
Beide Aufgaben SHALL eine Vorschau anbieten: die stündliche, welche Prozesse sie starten, abbrechen und abschliessen würde, die tägliche, wie viele Mails sie versenden und welche Prozesse sie löschen würde. Eine Vorschau MUST NOT etwas ändern oder versenden.

#### Scenario: Neue Prozessart prüfen
- **GIVEN** eine neue Prozessart mit 12 bestehenden Anlässen
- **WHEN** die Vorschau der stündlichen Aufgabe läuft
- **THEN** nennt sie 12 Starts mit den Ids, und es gibt keinen neuen Prozess
