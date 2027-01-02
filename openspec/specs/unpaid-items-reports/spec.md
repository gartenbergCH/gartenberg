# unpaid-items-reports Specification

## Purpose

Die für Finanzen und Mitglieder zuständigen Personen sehen wöchentlich, welche Anteilscheine und Rechnungen seit längerem unbezahlt sind und welche Rechnungen noch zu erstellen, zu veröffentlichen oder per Mail anzukündigen sind, ohne selbst danach suchen zu müssen.

## Requirements

### Requirement: Meldung unbezahlter Anteilscheine
Das System SHALL montags ab 6 Uhr alle Anteilscheine ohne Zahlungsdatum melden, die vor mindestens 30 Tagen erzeugt und nicht gekündigt wurden, die ältesten zuerst. Je Anteilschein MUST die Mail Nummer, Name, Erzeugungsdatum und einen Link auf den Anteilschein in der Datenverwaltung nennen. Ohne Fall MUST NOT eine Mail versendet werden. Empfänger sind die Personen mit «Meldung unbezahlter Anteilscheine erhalten».

#### Scenario: Grenze von 30 Tagen
- **GIVEN** zwei unbezahlte Anteilscheine, erzeugt vor 29 und vor 30 Tagen
- **WHEN** die Meldung läuft
- **THEN** nennt sie nur den zweiten

#### Scenario: Vor der Bezahlung gekündigt
- **WHEN** ein unbezahlter Anteilschein gekündigt wurde
- **THEN** wird er nicht gemeldet

#### Scenario: Ohne Erzeugungsdatum
- **WHEN** bei einem unbezahlten Anteilschein das Erzeugungsdatum fehlt
- **THEN** wird er gemeldet, mit dem Vermerk «unbekannt»

#### Scenario: Bis zur Zahlung
- **GIVEN** ein gemeldeter Anteilschein
- **WHEN** er vor dem nächsten Montag bezahlt wird
- **THEN** fehlt er in der nächsten Meldung

### Requirement: Gemeinsame Mail zu den Rechnungen
Das System SHALL montags ab 6 Uhr anstehende, unveröffentlichte, nicht angekündigte und unbezahlte Rechnungen in einer einzigen Mail melden, in dieser Reihenfolge. Abschnitte ohne Fall MUST fehlen. Ohne Fall in allen vier MUST NOT eine Mail versendet werden. Empfänger sind die Personen mit «Meldung zu Rechnungen erhalten».

#### Scenario: Mehrere Punkte offen
- **GIVEN** eine unveröffentlichte und eine seit 30 Tagen unbezahlte, angekündigte Rechnung
- **WHEN** die Meldung läuft
- **THEN** geht an jede zugewiesene Person genau eine Mail mit diesen zwei Abschnitten, der unveröffentlichten zuerst

#### Scenario: Nichts offen
- **GIVEN** alle Rechnungen sind erstellt, veröffentlicht, angekündigt und bezahlt
- **WHEN** die Meldung läuft
- **THEN** geht keine Mail hinaus

#### Scenario: Bisherige Empfänger
- **GIVEN** Anna war vor der Umstellung die Meldung unbezahlter Rechnungen zugewiesen, Beat über eine Gruppe
- **WHEN** die Meldung danach läuft
- **THEN** erhalten beide die Mail ohne neue Zuweisung

### Requirement: Meldung anstehender Rechnungen
Die Mail SHALL je Geschäftsjahr die Anzahl Mitglieder nennen, für die noch eine Rechnung zu erstellen ist, das älteste Geschäftsjahr zuerst, mit Link auf «Anstehende Rechnungen». Sie MUST alle angelegten Geschäftsjahre berücksichtigen und dieselben Mitglieder zählen wie jene Seite, auch bei einem Betrag von 0. Geschäftsjahre ohne anstehende Rechnung MUST fehlen.

#### Scenario: Mehrere Geschäftsjahre
- **GIVEN** für 2024 stehen zwei Mitglieder an, für 2025 keines und für 2026 eines
- **WHEN** die Meldung läuft
- **THEN** nennt die Mail 2024 mit 2 und danach 2026 mit 1, 2025 fehlt

#### Scenario: Nachträglich dazugekommen
- **GIVEN** ein Mitglied hat für 2026 eine Rechnung und erhält danach einen weiteren Bestandteil im selben Jahr
- **WHEN** die Meldung läuft
- **THEN** zählt das Mitglied für 2026 als anstehend

#### Scenario: Mehrere Bestandteile
- **WHEN** bei einem Mitglied zwei Bestandteile desselben Geschäftsjahrs nicht verrechnet sind
- **THEN** zählt es einmal

#### Scenario: Zuschlag
- **WHEN** bei einem Mitglied nur ein Zuschlag oder Rabatt nicht verrechnet ist
- **THEN** zählt es als anstehend

#### Scenario: Betrag 0
- **WHEN** der einzige nicht verrechnete Bestandteil eines Mitglieds CHF 0 kostet
- **THEN** zählt es als anstehend

#### Scenario: Rechnung erstellt
- **GIVEN** ein gemeldetes Geschäftsjahr
- **WHEN** alle Rechnungen dafür vor dem nächsten Montag erstellt werden
- **THEN** fehlt es in der nächsten Mail bei den anstehenden

### Requirement: Meldung unveröffentlichter Rechnungen
Die Mail SHALL die Anzahl aller unveröffentlichten Rechnungen nennen, unabhängig von Alter und Geschäftsjahr, mit Link auf «Unveröffentlichte Rechnungen».

#### Scenario: Heute erstellt
- **WHEN** eine heute erstellte Rechnung noch nicht veröffentlicht ist
- **THEN** zählt sie als unveröffentlicht

### Requirement: Meldung nicht angekündigter Rechnungen
Die Mail SHALL die Anzahl aller veröffentlichten Rechnungen nennen, zu denen noch keine Mail an das Mitglied vermerkt ist, unabhängig von Alter und Geschäftsjahr, mit Link auf «E-Mails für Rechnungen senden». Unveröffentlichte MUST NOT hier zählen.

#### Scenario: Veröffentlicht, aber nicht angekündigt
- **WHEN** eine Rechnung veröffentlicht und ihre Mail noch nicht versendet ist
- **THEN** zählt sie als nicht angekündigt

#### Scenario: Weder veröffentlicht noch angekündigt
- **WHEN** eine Rechnung weder veröffentlicht noch angekündigt ist
- **THEN** zählt sie nur als unveröffentlicht

#### Scenario: Zusätzlich unbezahlt
- **WHEN** eine veröffentlichte, nicht angekündigte Rechnung seit 30 Tagen unbezahlt ist
- **THEN** erscheint sie in beiden Abschnitten

### Requirement: Meldung unbezahlter Rechnungen
Die Mail zu den Rechnungen SHALL alle veröffentlichten, nicht als bezahlt geltenden Rechnungen melden, deren Rechnungsdatum mindestens 30 Tage zurückliegt, die ältesten zuerst. Ob das Mitglied noch ein Abo hat, ist unerheblich.

#### Scenario: Grenze von 30 Tagen
- **GIVEN** zwei unbezahlte Rechnungen mit Rechnungsdatum vor 29 und vor 30 Tagen
- **WHEN** die Meldung läuft
- **THEN** nennt sie nur die zweite als unbezahlt

#### Scenario: Noch nicht veröffentlicht
- **WHEN** eine alte, unbezahlte Rechnung nicht veröffentlicht ist
- **THEN** wird sie nicht als unbezahlt gemeldet, sondern als unveröffentlicht

#### Scenario: Ehemaliges Mitglied
- **WHEN** eine unbezahlte Rechnung einem Mitglied ohne Abo gehört
- **THEN** wird sie gemeldet

### Requirement: Angaben je Rechnung
Die Mail SHALL je unbezahlte Rechnung Nummer, Name, Rechnungsdatum, Geschäftsjahr, Betrag, offenen Betrag und einen Link auf die Rechnung in der Datenverwaltung nennen, dazu die Summe der offenen Beträge. Der offene Betrag MUST der Rechnungsbetrag abzüglich aller erfassten Zahlungen sein, mit zwei Nachkommastellen.

#### Scenario: Teilzahlung
- **GIVEN** eine Rechnung über 1200 Franken mit einer Zahlung von 450 Franken
- **WHEN** die Meldung läuft
- **THEN** nennt die Mail 1200.00 als Betrag und 750.00 als offen

#### Scenario: Summe
- **WHEN** zwei Rechnungen mit 750.00 und 300.50 offen sind
- **THEN** nennt die Mail als Summe 1050.50

### Requirement: Protokoll der Zahlungsmeldungen
Das Ergebnis im Protokoll SHALL die Anzahl gemeldeter Anteilscheine bzw. die Anzahl je gemeldeten Punkt zu den Rechnungen und der Empfänger nennen, der Ablauf jeden Fall mit seiner Id, bei anstehenden Rechnungen das Geschäftsjahr und die Ids der Mitglieder. Namen und E-Mail-Adressen MUST in beiden fehlen.

#### Scenario: Rechnungen gemeldet
- **WHEN** drei unbezahlte Rechnungen an eine Person gemeldet wurden
- **THEN** nennt das Ergebnis drei unbezahlte Rechnungen und einen Empfänger, der Ablauf die Ids der drei Rechnungen

#### Scenario: Anstehende Rechnungen gemeldet
- **WHEN** für 2024 zwei und für 2026 ein Mitglied gemeldet wurden
- **THEN** nennt das Ergebnis drei anstehende Rechnungen, der Ablauf je Geschäftsjahr die Ids der Mitglieder
