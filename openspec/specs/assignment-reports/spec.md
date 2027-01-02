# assignment-reports Specification

## Purpose

Die Verantwortlichen erfahren von selbst, wer neu mitarbeitet, welche ausgeschriebenen Arbeitseinsätze auf der Startseite fehlen und wo in der Ernteverteilung noch Leute fehlen.

## Requirements

### Requirement: Meldung von Ersteinschreibungen
Das System SHALL täglich ab 6 Uhr die Mitglieder melden, deren erster nicht abgesagter Arbeitseinsatz in der Zukunft liegt und die noch nicht gemeldet wurden, geordnet nach Einsatzzeitpunkt. Je Mitglied MUST die Mail Name, E-Mail-Adresse, Zeitpunkt und Bezeichnung des Einsatzes und einen Link auf den Einsatz nennen. Empfänger sind die Personen mit «Meldung von Ersteinschreibungen erhalten».

#### Scenario: Erste Einschreibung
- **GIVEN** Anna war noch nie bei einem Einsatz und schreibt sich für den 12.3. und den 20.3. ein
- **WHEN** die Meldung am 1.3. läuft
- **THEN** nennt die Mail Anna einmal, mit dem Einsatz vom 12.3.

#### Scenario: Schon einmal dabei
- **GIVEN** Beat leistete letztes Jahr einen Einsatz
- **WHEN** er sich für einen künftigen Einsatz einschreibt
- **THEN** wird er nicht gemeldet

#### Scenario: Früherer Einsatz abgesagt
- **GIVEN** Carlas einziger früherer Einsatz wurde abgesagt
- **WHEN** sie sich für einen künftigen Einsatz einschreibt
- **THEN** wird sie gemeldet

#### Scenario: Niemand neu
- **WHEN** es keine neue Ersteinschreibung gibt
- **THEN** wird keine Mail versendet, und der Lauf ist erfolgreich

### Requirement: Ersteinschreibung nur einmal melden
Ein Mitglied SHALL nach einer versendeten Meldung nie mehr als Ersteinschreibung gemeldet werden, auch wenn es sich ab- und für einen anderen Einsatz wieder einschreibt. Ging keine Mail hinaus, weil der Versand scheiterte oder niemand zugewiesen ist, MUST das Mitglied beim nächsten Lauf wieder gemeldet werden, solange sein erster Einsatz in der Zukunft liegt.

#### Scenario: Am nächsten Tag
- **GIVEN** Anna wurde heute gemeldet
- **WHEN** die Meldung morgen läuft
- **THEN** nennt sie Anna nicht mehr

#### Scenario: Umgemeldet
- **GIVEN** Anna wurde gemeldet, meldet sich ab und schreibt sich für einen anderen Einsatz ein
- **WHEN** die Meldung läuft
- **THEN** nennt sie Anna nicht

#### Scenario: Versand gescheitert
- **GIVEN** der Mailserver war beim letzten Lauf nicht erreichbar
- **WHEN** die Meldung am nächsten Tag läuft
- **THEN** nennt sie Anna

#### Scenario: Zuweisung erst später
- **GIVEN** beim letzten Lauf hatte niemand die Berechtigung
- **WHEN** sie zugewiesen wird und die Meldung wieder läuft
- **THEN** nennt sie Anna

### Requirement: Meldung nicht gepinnter Einsätze
Das System SHALL täglich ab 6 Uhr alle ausgeschriebenen Einsätze melden, die nicht gepinnt sind, in der Zukunft liegen, nicht abgesagt sind und freie Plätze haben, die nächsten zuerst. Unbegrenzte Plätze gelten als frei. Selbständige Einsätze MUST NOT gemeldet werden. Ein Einsatz MUST täglich gemeldet werden, bis eine Bedingung wegfällt. Empfänger sind die Personen mit «Meldung nicht gepinnter Einsätze erhalten».

#### Scenario: Einmaliger und wiederkehrender Einsatz
- **GIVEN** je ein künftiger, nicht gepinnter einmaliger und wiederkehrender Einsatz mit freien Plätzen
- **WHEN** die Meldung läuft
- **THEN** nennt die Mail beide

#### Scenario: Pinnen bewirkt nichts mehr
- **WHEN** nicht gepinnte Einsätze vergangen, abgesagt oder voll besetzt sind
- **THEN** werden sie nicht gemeldet

#### Scenario: Unbegrenzte Plätze
- **WHEN** ein künftiger, nicht gepinnter Einsatz unbegrenzt viele Plätze hat
- **THEN** wird er gemeldet

#### Scenario: Selbständiger Einsatz
- **WHEN** ein von einem Mitglied beantragter Einsatz in der Zukunft liegt und nicht gepinnt ist
- **THEN** wird er nicht gemeldet

#### Scenario: Bis zum Pinnen
- **GIVEN** ein gemeldeter Einsatz
- **WHEN** er gepinnt wird
- **THEN** fehlt er in der nächsten Meldung

### Requirement: Angaben je nicht gepinntem Einsatz
Die Mail SHALL je Einsatz Zeitpunkt, Bezeichnung, freie Plätze, Zeitpunkt und Person der Erfassung und einen Link auf den Einsatz in der Datenverwaltung nennen. Ist die Erfassung in der Datenverwaltung nicht protokolliert, MUST der Einsatz trotzdem mit dem Vermerk «unbekannt» gemeldet werden.

#### Scenario: Erfasst in der Datenverwaltung
- **GIVEN** Dora hat den Einsatz am 5.2. in der Datenverwaltung angelegt, Emil hat ihn später geändert
- **WHEN** die Meldung läuft
- **THEN** nennt sie den 5.2. und Dora

#### Scenario: Kein Protokolleintrag
- **WHEN** zu einem nicht gepinnten Einsatz kein Eintrag über das Anlegen besteht
- **THEN** steht er in der Mail, mit «unbekannt» als Erfassung

### Requirement: Besetzung der Ernteverteilung
Das System SHALL monatlich ab dem 1. um 6 Uhr alle nicht abgesagten Einsätze der festgelegten Jobarten der Ernteverteilung im folgenden Kalendermonat melden. Massgebend ist der Monat nach dem Tag des Laufs, in Schweizer Zeit. Gibt es keine solchen Einsätze, MUST NOT eine Mail versendet werden. Empfänger sind die Personen mit «Meldung zur Besetzung der Ernteverteilung erhalten».

#### Scenario: Folgemonat über den Jahreswechsel
- **WHEN** die Meldung am 1.12.2026 läuft
- **THEN** umfasst sie die Einsätze vom 1.1.2027 bis und mit 31.1.2027

#### Scenario: Von Hand während des Monats
- **WHEN** die Aufgabe am 15.12.2026 von Hand gestartet wird
- **THEN** umfasst sie ebenfalls den Januar 2027

#### Scenario: Andere Einsätze
- **WHEN** im Folgemonat ein Aktionstag, ein Vorabpacken und eine abgesagte Verteilfahrt stehen
- **THEN** fehlen alle drei in der Mail

#### Scenario: Keine Einsätze
- **WHEN** im Folgemonat kein Einsatz dieser Jobarten steht
- **THEN** wird keine Mail versendet, und der Lauf ist erfolgreich

### Requirement: Angaben zur Besetzung
Die Mail SHALL die Einsätze nach Tagen gruppiert und nach Zeitpunkt geordnet zeigen, je Einsatz Jobart, belegte und gesamte Plätze und einen Link auf die Einsatzseite, die ohne Verwaltungsrechte zugänglich ist.

#### Scenario: Mehrere Einsätze am selben Tag
- **GIVEN** am 7.1. ein Abpacken mit 4 von 6 und eine Verteilfahrt mit 2 von 2 belegten Plätzen
- **WHEN** die Meldung läuft
- **THEN** stehen beide unter dem 7.1., je mit Jobart, belegten und gesamten Plätzen und Link

### Requirement: Kennzeichnung der Besetzung
Einsätze mit weniger belegten als gesamten Plätzen gelten als unterbesetzt und SHALL mit einem roten Punkt (🔴) und der Zahl freier Plätze gekennzeichnet sein; ihre Anzahl MUST zu Beginn stehen. Alle anderen, auch solche mit unbegrenzten Plätzen, gelten als besetzt und MUST mit einem grünen Punkt (🟢) gekennzeichnet sein.

#### Scenario: Unterbesetzt und besetzt
- **GIVEN** am 7.1. ein Abpacken mit 4 von 6 und eine Verteilfahrt mit 2 von 2 belegten Plätzen
- **WHEN** die Meldung läuft
- **THEN** steht das Abpacken mit rotem Punkt und 2 freien Plätzen in der Mail, die Verteilfahrt mit grünem Punkt
- **AND** die Mail nennt zu Beginn 1 von 2 Einsätzen als unterbesetzt

#### Scenario: Alles besetzt
- **WHEN** alle Einsätze des Folgemonats besetzt sind
- **THEN** geht die Mail trotzdem hinaus und sagt das

### Requirement: Festgelegte Jobarten
Eine Jobart SHALL an ihrem angezeigten Namen erkannt werden, ohne einen solchen an ihrem Namen. Gibt es eine festgelegte Jobart der Ernteverteilung in der Datenverwaltung nicht, MUST die Aufgabe fehlschlagen und den fehlenden Namen nennen. Eine unvollständige Besetzung MUST NOT versendet werden.

#### Scenario: Angezeigter Name
- **GIVEN** die Jobart «Abpacken/Verteilen» hat den angezeigten Namen «Abpacken», festgelegt ist «Abpacken»
- **WHEN** die Meldung läuft
- **THEN** sind ihre Einsätze enthalten, bezeichnet als «Abpacken»

#### Scenario: Jobart umbenannt
- **GIVEN** die Jobart «Verteilfahrt» wurde umbenannt
- **WHEN** die Meldung läuft
- **THEN** geht keine Besetzung hinaus, und die Fehlermeldung nennt «Verteilfahrt»

### Requirement: Protokoll der Einsatzmeldungen
Das Ergebnis im Protokoll SHALL die Anzahl gemeldeter Fälle und Empfänger nennen, der Ablauf jeden Fall mit der Id des Einsatzes, bei Ersteinschreibungen auch mit der des Mitglieds. Namen und E-Mail-Adressen MUST in beiden fehlen.

#### Scenario: Ersteinschreibungen gemeldet
- **WHEN** zwei Ersteinschreibungen an drei Personen gemeldet wurden
- **THEN** nennt das Ergebnis beide Anzahlen, der Ablauf die Ids der zwei Mitglieder und Einsätze
