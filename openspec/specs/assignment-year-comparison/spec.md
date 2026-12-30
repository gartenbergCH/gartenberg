# assignment-year-comparison Specification

## Purpose

Die Verwaltung vergleicht je Monat zweier Jahre, wie viele Plätze in Arbeitseinsätzen ausgeschrieben und wie viele Einsätze belegt sind, um die Beteiligung der Mitglieder zu beurteilen.

## Requirements

### Requirement: Menüpunkt und Zugriff
Das Adminmenü SHALL unter «Arbeitseinsätze» den Punkt «Jahresvergleich» anzeigen, der auf den Vergleich führt. Menüpunkt und Seite MUST dieselbe Berechtigung verlangen wie die bestehende Einsatzübersicht (Arbeitseinsätze ansehen oder ändern).

#### Scenario: Berechtigte Person
- **WHEN** eine Person mit der Berechtigung, Arbeitseinsätze anzusehen, die Seite über das Menü öffnet
- **THEN** sieht sie den Vergleich
- **AND** das Untermenü «Arbeitseinsätze» ist aufgeklappt

#### Scenario: Person ohne Berechtigung
- **WHEN** ein eingeloggtes Mitglied ohne diese Berechtigung die Adresse der Seite aufruft
- **THEN** wird der Zugriff verweigert
- **AND** das Menü zeigt den Punkt nicht

### Requirement: Jahresauswahl
Die Seite SHALL zwei Jahre vergleichen, beide wählbar aus den letzten sechs Kalenderjahren einschliesslich des laufenden. Vorausgewählt MUST das Vorjahr als erstes und das laufende Jahr als zweites Jahr sein. Fehlt ein Jahr in der Adresse, ist es ungültig oder nicht wählbar, MUST für dieses Jahr die Vorauswahl gelten.

#### Scenario: Ohne Jahresauswahl
- **GIVEN** das laufende Jahr ist 2026
- **WHEN** die Seite ohne Jahre geöffnet wird
- **THEN** stehen in beiden Auswahlfeldern 2021 bis 2026 zur Auswahl
- **AND** verglichen wird 2025 mit 2026

#### Scenario: Andere Jahre
- **WHEN** 2022 und 2024 gewählt und verglichen werden
- **THEN** zeigt die Tabelle 2022 und 2024 in dieser Reihenfolge
- **AND** beide Jahre bleiben in den Auswahlfeldern gewählt

#### Scenario: Ungültiges Jahr
- **GIVEN** das laufende Jahr ist 2026
- **WHEN** die Seite mit dem ersten Jahr «abc», 1900 oder 999999999 und dem zweiten Jahr 2024 aufgerufen wird
- **THEN** vergleicht sie 2025 mit 2024

### Requirement: Ausgeschriebene Plätze und belegte Einsätze
Je Monat SHALL «Ausgeschrieben» die Summe der erfassten Plätze aller Einsätze sein und «Belegt» die Summe der Werte aller Zuweisungen auf diese Einsätze. Abgesagte Einsätze MUST NOT zählen, noch bevorstehende MUST mitzählen. Massgebend ist der Monat, in dem der Einsatz in Schweizer Zeit beginnt.

#### Scenario: Mehrere Einsätze und Zuweisungen im Monat
- **GIVEN** im Januar gibt es einen Einsatz mit 5 Plätzen und Zuweisungen mit den Werten 2 und 1.5 sowie einen mit 3 Plätzen und einer Zuweisung mit dem Wert 1
- **WHEN** das Jahr verglichen wird
- **THEN** steht im Januar bei «Ausgeschrieben» 8 und bei «Belegt» 4.5

#### Scenario: Abgesagter Einsatz
- **GIVEN** ein abgesagter Einsatz mit 9 Plätzen
- **WHEN** das Jahr verglichen wird
- **THEN** zählen weder seine Plätze noch seine Zuweisungen

#### Scenario: Bevorstehender Einsatz
- **GIVEN** ein Einsatz mit 6 Plätzen später im laufenden Jahr, für den sich eine Person angemeldet hat
- **WHEN** das laufende Jahr verglichen wird
- **THEN** zählen seine Plätze und die Anmeldung in seinem Monat

#### Scenario: Einsatz ohne Anmeldung
- **GIVEN** in einem Monat gibt es nur einen Einsatz mit 4 Plätzen, für den niemand angemeldet ist
- **WHEN** das Jahr verglichen wird
- **THEN** steht bei «Ausgeschrieben» 4 und bei «Belegt» 0

#### Scenario: Beginn kurz nach Mitternacht am 1. Januar
- **GIVEN** ein Einsatz beginnt am 1.1.2026 um 00:30 Schweizer Zeit
- **WHEN** 2025 und 2026 verglichen werden
- **THEN** zählt er im Januar 2026 und nicht im Dezember 2025

### Requirement: Monatstabelle mit laufendem Total
Die Tabelle SHALL für beide Jahre alle zwölf Monate zeigen, je Jahr mit «Ausgeschrieben» und «Belegt». Neben jedem Monatswert MUST in Klammern das laufende Total seit Jahresbeginn stehen, in der letzten Zeile das Gesamttotal des Jahres. Ein Monat ohne Einsatz MUST einen Strich statt einer Zahl zeigen, mit unverändertem laufendem Total. Ein Hinweis MUST die Spalten und die Klammern erklären.

#### Scenario: Laufendes Total und Gesamttotal
- **GIVEN** ein Jahr mit 10 Plätzen im Januar, 8 im Februar und 4 im Dezember
- **WHEN** es verglichen wird
- **THEN** stehen bei «Ausgeschrieben» im Januar 10 (10), im Februar 8 (18) und im Dezember 4 (22)
- **AND** das Gesamttotal ist 22

#### Scenario: Monat ohne Einsatz
- **GIVEN** dasselbe Jahr ohne Einsatz im März
- **WHEN** es verglichen wird
- **THEN** steht im März ein Strich mit dem laufenden Total (18)

#### Scenario: Jahr ohne Einsätze
- **WHEN** ein wählbares Jahr ohne erfasste Einsätze verglichen wird
- **THEN** zeigt jeder Monat dieses Jahres einen Strich und das Gesamttotal ist 0
