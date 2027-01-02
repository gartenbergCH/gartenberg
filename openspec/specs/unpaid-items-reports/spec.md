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

### Requirement: Meldung unbezahlter Rechnungen
Das System SHALL montags ab 6 Uhr alle veröffentlichten, nicht als bezahlt geltenden Rechnungen melden, deren Rechnungsdatum mindestens 30 Tage zurückliegt, die ältesten zuerst. Ob das Mitglied noch ein Abo hat, ist unerheblich. Ohne Fall MUST NOT eine Mail versendet werden. Empfänger sind die Personen mit «Meldung unbezahlter Rechnungen erhalten».

#### Scenario: Grenze von 30 Tagen
- **GIVEN** zwei unbezahlte Rechnungen mit Rechnungsdatum vor 29 und vor 30 Tagen
- **WHEN** die Meldung läuft
- **THEN** nennt sie nur die zweite

#### Scenario: Noch nicht veröffentlicht
- **WHEN** eine alte, unbezahlte Rechnung nicht veröffentlicht ist
- **THEN** wird sie nicht gemeldet

#### Scenario: Ehemaliges Mitglied
- **WHEN** eine unbezahlte Rechnung einem Mitglied ohne Abo gehört
- **THEN** wird sie gemeldet

### Requirement: Angaben je Rechnung
Die Mail SHALL je Rechnung Nummer, Name, Rechnungsdatum, Geschäftsjahr, Betrag, offenen Betrag und einen Link auf die Rechnung in der Datenverwaltung nennen, dazu die Summe der offenen Beträge. Der offene Betrag MUST der Rechnungsbetrag abzüglich aller erfassten Zahlungen sein, mit zwei Nachkommastellen.

#### Scenario: Teilzahlung
- **GIVEN** eine Rechnung über 1200 Franken mit einer Zahlung von 450 Franken
- **WHEN** die Meldung läuft
- **THEN** nennt die Mail 1200.00 als Betrag und 750.00 als offen

#### Scenario: Summe
- **WHEN** zwei Rechnungen mit 750.00 und 300.50 offen sind
- **THEN** nennt die Mail als Summe 1050.50

### Requirement: Protokoll der Zahlungsmeldungen
Das Ergebnis im Protokoll SHALL die Anzahl gemeldeter Anteilscheine bzw. Rechnungen und der Empfänger nennen, der Ablauf jeden Fall mit seiner Id. Namen und E-Mail-Adressen MUST in beiden fehlen.

#### Scenario: Rechnungen gemeldet
- **WHEN** drei Rechnungen an eine Person gemeldet wurden
- **THEN** nennt das Ergebnis drei Rechnungen und einen Empfänger, der Ablauf die Ids der drei Rechnungen
