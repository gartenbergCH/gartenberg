# key-figures-history Specification

## Purpose

Die Verwaltung sieht, wie sich die Anzahl aktiver Abos und aktiver Anteilscheine über einen frei wählbaren Zeitraum entwickelt hat.

## Requirements

### Requirement: Zwei Verlaufsseiten

Das System SHALL je eine Seite «Aboverlauf» und «Anteilscheinverlauf» anbieten, die den Verlauf als Diagramm und als Tabelle mit denselben Werten zeigt. Beide MUST die Berechtigung «Kennzahlen ansehen» verlangen.

#### Scenario: Aboverlauf öffnen

- **WHEN** eine berechtigte Person «Kennzahlen» > «Aboverlauf» öffnet
- **THEN** sieht sie Diagramm und Tabelle der aktiven Abos
- **AND** das Untermenü «Kennzahlen» ist aufgeklappt

#### Scenario: Person ohne Berechtigung

- **WHEN** ein eingeloggtes Mitglied ohne die Berechtigung eine der beiden Adressen aufruft
- **THEN** wird der Zugriff verweigert

### Requirement: Aktive Abos

Ein Abo SHALL an einem Tag als aktiv zählen, wenn es aktiviert und nicht deaktiviert ist, sein Hauptbezüger ihm an diesem Tag angehört und mindestens ein Bestandteil läuft. Der Tag der Deaktivierung zählt noch. Jedes Abo MUST höchstens einmal zählen.

#### Scenario: Mehrere Bestandteile

- **WHEN** ein Abo an einem Tag einen Ernteanteil und zwei Hofprodukte hat
- **THEN** zählt es einmal

#### Scenario: Unterbruch

- **WHEN** ein Abo an einem Tag aktiviert ist, aber kein Bestandteil läuft
- **THEN** zählt es an diesem Tag nicht

#### Scenario: Letzter Tag

- **WHEN** ein Abo am 31.12.2026 deaktiviert ist
- **THEN** zählt es am 31.12.2026 und nicht am 1.1.2027

### Requirement: Aktive Anteilscheine

Ein Anteilschein SHALL an einem Tag als aktiv zählen, wenn er bis und mit diesem Tag bezahlt und nicht vor diesem Tag beendet ist. Gezählt werden Anteilscheine, nicht Personen.

#### Scenario: Unbezahlt

- **WHEN** ein Anteilschein noch nicht bezahlt ist
- **THEN** zählt er nicht

#### Scenario: Mehrere pro Person

- **WHEN** eine Person drei aktive Anteilscheine hält
- **THEN** zählen drei

### Requirement: Berechnung aus den aktuellen Betriebsdaten

Der Verlauf SHALL bei jedem Aufruf für jeden Zeitpunkt aus den aktuellen Betriebsdaten berechnet werden. Für jeden Tag seit Datenbeginn MUST ein Wert verfügbar sein, ohne vorgängige Aufgabe.

#### Scenario: Nachträgliche Korrektur

- **WHEN** das Aktivierungsdatum eines Abos in der Datenverwaltung um einen Monat vorverlegt wird
- **THEN** zählt das Abo beim nächsten Aufruf auch in diesem Monat

### Requirement: Zeitraum wählen

Die Seiten SHALL die Wahl von Beginn und Ende sowie die Schnellwahl «Letzte 30 Tage», «Letzte 365 Tage» und «Gesamter Zeitraum» anbieten; die aktive Schnellwahl ist gekennzeichnet. Vorgabe MUST «Letzte 30 Tage» bis heute sein. Der Zeitraum wird auf Datenbeginn und heute begrenzt.

#### Scenario: Ohne Auswahl

- **WHEN** die Seite ohne Angaben geöffnet wird
- **THEN** zeigt sie die letzten 30 Tage einschliesslich heute

#### Scenario: Ende in der Zukunft

- **WHEN** ein Ende nach heute gewählt wird
- **THEN** endet der Verlauf heute

#### Scenario: Ungültiger Zeitraum

- **WHEN** der Beginn nach dem Ende liegt oder ein Datum unlesbar ist
- **THEN** zeigt die Seite die letzten 30 Tage und eine Meldung zum ungültigen Zeitraum

### Requirement: Datenbeginn

Die Seiten SHALL ausweisen, seit wann Werte vorliegen: beim Aboverlauf die früheste Aktivierung eines Abos, beim Anteilscheinverlauf die früheste Bezahlung eines Anteilscheins. Ohne Datenbeginn MUST statt des Verlaufs ein Hinweis erscheinen.

#### Scenario: Gesamter Zeitraum

- **GIVEN** der erste Anteilschein wurde am 12.4.2021 bezahlt
- **WHEN** im Anteilscheinverlauf «Gesamter Zeitraum» gewählt wird
- **THEN** beginnt der Zeitraum am 12.4.2021

#### Scenario: Keine Daten

- **WHEN** noch kein Anteilschein bezahlt ist
- **THEN** zeigt der Anteilscheinverlauf einen Hinweis und keine Schnellwahl «Gesamter Zeitraum»

### Requirement: Auflösung nach Länge des Zeitraums

Der Verlauf SHALL bis 90 Tage Tageswerte zeigen, von 91 bis 730 Tagen Wochenwerte und darüber Monatswerte. Eine Woche (Montag bis Sonntag) oder ein Monat MUST durch den letzten Tag vertreten sein, der im Zeitraum liegt. Auflösung und Anzahl Werte werden ausgewiesen.

#### Scenario: Grenzen

- **WHEN** der Zeitraum 90, 91, 730 oder 731 Tage umfasst
- **THEN** erscheinen Tages-, Wochen-, Wochen- bzw. Monatswerte

#### Scenario: Angebrochener Monat

- **WHEN** der Zeitraum vom 1.1.2024 bis 15.2.2026 dauert
- **THEN** stehen die letzten beiden Werte beim 31.01.2026 und beim 15.02.2026

### Requirement: Wertachse

Die Wertachse SHALL beim nächsttieferen vollen Hundert des tiefsten Werts beginnen und beim nächsthöheren des höchsten enden, mindestens aber 100 umfassen, damit kleine Schwankungen nicht gross wirken.

#### Scenario: Kleine Schwankung

- **WHEN** alle Werte zwischen 159 und 169 liegen
- **THEN** reicht die Achse von 100 bis 200

#### Scenario: Konstantes volles Hundert

- **WHEN** alle Werte 200 sind
- **THEN** reicht die Achse von 200 bis 300
