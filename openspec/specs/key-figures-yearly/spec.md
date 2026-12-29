# key-figures-yearly Specification

## Purpose

Die Verwaltung vergleicht die Betriebsjahre der Genossenschaft anhand fester Kennzahlen zu Abos, Genossenschaftern, Umsatz und Arbeitseinsätzen, um Veränderungen früh zu erkennen.

## Requirements

### Requirement: Menüpunkt und Zugriff

Das Adminmenü SHALL den Punkt «Kennzahlen» mit den Unterpunkten «Jahreskennzahlen», «Aboverlauf» und «Anteilscheinverlauf» anzeigen. Menü und Jahreskennzahlen MUST die Berechtigung «Kennzahlen ansehen» verlangen, die sich in der Datenverwaltung zuweisen lässt.

#### Scenario: Berechtigte Person

- **WHEN** eine Person mit der Berechtigung die Jahreskennzahlen über das Menü öffnet
- **THEN** sieht sie die Seite
- **AND** das Untermenü «Kennzahlen» ist aufgeklappt

#### Scenario: Person ohne Berechtigung

- **WHEN** ein eingeloggtes Mitglied ohne die Berechtigung die Adresse der Seite aufruft
- **THEN** wird der Zugriff verweigert
- **AND** im Menü fehlt «Kennzahlen»

### Requirement: Jahre und Stichtag

Die Seite SHALL alle Kalenderjahre vom ersten Betriebsjahr (früheste Abo-Aktivierung oder früheste Bezahlung eines Anteilscheins) bis zum laufenden zeigen. Stichtag MUST der 31.12. sein, im laufenden Jahr der heutige Tag. Zeitraumbezogene Kennzahlen zählen vom 1.1. bis und mit Stichtag, Bestände den Zustand am Stichtag. Das laufende Jahr MUST als Zwischenstand mit Datum erkennbar sein.

#### Scenario: Laufendes Jahr

- **GIVEN** heute ist der 15.3.2027 und das erste Abo wurde 2021 aktiviert
- **WHEN** die Seite geöffnet wird
- **THEN** zeigt sie die Jahre 2021 bis 2027
- **AND** 2027 ist als Zwischenstand per 15.03.2027 gekennzeichnet

#### Scenario: Künftige Ereignisse

- **GIVEN** heute ist der 15.3.2027 und ein Abo ist per 30.6.2027 deaktiviert
- **WHEN** die Seite geöffnet wird
- **THEN** zählt es 2027 noch als aktiv und nicht als gekündigt

#### Scenario: Keine Betriebsdaten

- **WHEN** weder ein aktiviertes Abo noch ein bezahlter Anteilschein besteht
- **THEN** zeigt die Seite einen Hinweis statt leerer Diagramme

### Requirement: Berechnung aus den aktuellen Betriebsdaten

Alle Werte SHALL bei jedem Aufruf aus den aktuellen Betriebsdaten berechnet werden, auch die der abgeschlossenen Jahre. Eine Korrektur in der Datenverwaltung MUST beim nächsten Aufruf sichtbar sein.

#### Scenario: Nachträgliche Korrektur

- **GIVEN** 2024 weist 10 gekündigte Abos aus
- **WHEN** ein Deaktivierungsdatum von 2024 auf 2025 korrigiert und die Seite neu geladen wird
- **THEN** weist 2024 noch 9 gekündigte Abos aus

### Requirement: Diagramme und Wertetabellen

Die Seite SHALL je Zeile dieser Liste ein Diagramm mit einer Linie je Kennzahl und eine Wertetabelle zeigen, in dieser Reihenfolge: neue Abos (regulär, Probe); Aboveränderungen (gekündigt, erhöht, reduziert); Ferienstops; verlängerte Probeabos; Genossenschafter; aktive Abos; Gemüseabos (ganz, halb, mini, Ernteanteile); je Hofprodukt eines; Aboumsatz; Arbeitseinsätze (geleistet, Soll, fehlend); Samstage mit Einsätzen; Samstagseinsätze; erfüllte Einsatzpflicht.

#### Scenario: Mehrere Linien

- **WHEN** das Diagramm «Aboveränderungen» angezeigt wird
- **THEN** hat es drei unterscheidbare Linien mit Legende
- **AND** die Wertetabelle hat je Kennzahl eine Zeile und je Jahr eine Spalte

### Requirement: Beschreibung und Einheit

Zu jeder Kennzahl SHALL eine Beschreibung stehen, die sagt, was sie zählt und was nicht. Prozentwerte MUST das Prozentzeichen tragen und auf einer Achse von 0 bis 100 % stehen, der Umsatz MUST in ganzen Franken mit Tausendertrennzeichen erscheinen.

#### Scenario: Prozentwert

- **WHEN** 7 von 9 Probeabos eines Jahres verlängert wurden
- **THEN** steht in der Tabelle «77.8%»

#### Scenario: Umsatz

- **WHEN** der Aboumsatz eines Jahres 123456 Franken beträgt
- **THEN** steht in der Tabelle der Betrag mit Tausendertrennzeichen und «CHF»

### Requirement: Jahre ohne Werte

Ein Diagramm SHALL mit dem ersten Jahr beginnen, in dem eine seiner Linien einen Wert ungleich null hat; hat keine je einen Wert, bleiben alle Jahre stehen. Ein nicht bestimmbarer Wert MUST als Lücke im Diagramm und als «–» in der Tabelle erscheinen, nicht als null.

#### Scenario: Späterer Beginn

- **GIVEN** das erste Betriebsjahr ist 2021 und Arbeitseinsätze sind ab 2022 erfasst
- **WHEN** die Seite geöffnet wird
- **THEN** beginnt das Diagramm «Arbeitseinsätze» 2022 und «Genossenschafter» 2021

#### Scenario: Kein beendetes Probeabo

- **WHEN** in einem Jahr zwischen Jahren mit Werten kein Probeabo geendet hat
- **THEN** steht bei «Verlängerte Probeabos» für dieses Jahr «–»

### Requirement: Gestartete und gekündigte Abos

Gestartet SHALL ein Abo in dem Jahr sein, in dem sein Aktivierungsdatum liegt, gekündigt in dem seines Deaktivierungsdatums. Gezählt wird das Abo, nicht der Bestandteil. Es MUST als Probeabo zählen, wenn sein zuerst aktivierter Gemüse-Bestandteil einen Probe-Typ hat, als regulär bei einem anderen Gemüse-Bestandteil. Ein Abo ohne Gemüse-Bestandteil zählt bei den Starts nicht.

#### Scenario: Grössenwechsel

- **WHEN** ein laufendes Abo von «Halb» auf «Ganz» wechselt
- **THEN** entsteht weder ein gestartetes noch ein gekündigtes Abo

#### Scenario: Probeabo mit Übertritt

- **WHEN** ein Abo mit «Halb Probekorb» startet und im selben Jahr zu «Halb» wechselt
- **THEN** zählt es einmal als gestartetes Probeabo und nicht als reguläres

### Requirement: Aboerhöhungen und Aboreduktionen

Die Korbgrössen SHALL aufsteigend Mini, Halb und Ganz sein. Folgt im selben Abo auf einen Bestandteil als nächster einer mit anderer Grösse, MUST dies als Erhöhung bzw. Reduktion im Jahr seines Beginns zählen. Wechsel von oder zu einem Probe-Typ zählen nicht.

#### Scenario: Erhöhung am selben Tag

- **WHEN** «Halb» am 1.7.2026 endet und «Ganz» am 1.7.2026 beginnt
- **THEN** zählt 2026 eine Erhöhung

#### Scenario: Übertritt aus dem Probeabo

- **WHEN** auf «Halb Probekorb» der Typ «Ganz» folgt
- **THEN** zählt weder eine Erhöhung noch eine Reduktion

### Requirement: Ferienstops

Als Ferienstop SHALL jede erfasste Absenz zählen, dazu jeder Unterbruch von mindestens einem Monat zwischen dem Ende eines Gemüse-Bestandteils und dem Beginn des nächsten im selben Abo. Ein Ferienstop MUST in jedem Jahr zählen, das er berührt.

#### Scenario: Über den Jahreswechsel

- **WHEN** ein Unterbruch vom 1.12.2025 bis 1.2.2026 dauert
- **THEN** zählt er 2025 und 2026 je einmal

#### Scenario: Kurze Lücke

- **WHEN** zwischen zwei Bestandteilen 10 Tage liegen
- **THEN** zählt kein Ferienstop

### Requirement: Verlängerte Probeabos

Der Anteil verlängerter Probeabos SHALL die im Jahr beendeten Probeabos mit regulärem Gemüse-Bestandteil im selben Abo ab Beginn des Probeabos durch alle im Jahr beendeten teilen, in Prozent mit einer Nachkommastelle. Ein Probeabo endet mit der Deaktivierung seines letzten Probe-Bestandteils. Ohne beendetes Probeabo MUST es keinen Wert geben.

#### Scenario: Verlängerung nach einer Lücke

- **WHEN** ein Probeabo am 30.9.2026 endet und im selben Abo am 1.1.2027 «Halb» beginnt
- **THEN** zählt es 2026 als beendet und verlängert

### Requirement: Genossenschafter

Als Genossenschafter SHALL jede Person einmal zählen, die am Stichtag mindestens einen bezahlten und nicht beendeten Anteilschein hält. Endet er am Stichtag, zählt er noch.

#### Scenario: Mehrere Anteilscheine

- **WHEN** eine Person am Stichtag drei bezahlte Anteilscheine hält
- **THEN** zählt sie einmal

### Requirement: Bestand an Gemüseabos

Ganze Abos, halbe Abos und Minikörbe SHALL die am Stichtag laufenden Gemüse-Bestandteile des jeweiligen Typs zählen, ohne Probe-Typen. Endet ein Bestandteil am Tag, an dem im selben Abo der nächste beginnt, MUST er an diesem Tag als beendet gelten. Ernteanteile sind 1 je ganzes, 0.5 je halbes Abo und 0.25 je Minikorb.

#### Scenario: Ernteanteile

- **WHEN** am Stichtag 10 ganze, 5 halbe Abos und 3 Minikörbe laufen
- **THEN** beträgt der Wert 13.25

#### Scenario: Wechsel am Stichtag

- **WHEN** «Halb» am 31.12. endet und «Ganz» im selben Abo am 31.12. beginnt
- **THEN** zählt nur das ganze Abo

### Requirement: Aktive Abos am Stichtag

Die Kennzahl «Aktive Abos» SHALL am Stichtag dieselbe Zahl zeigen wie der Aboverlauf für diesen Tag.

#### Scenario: Abgeschlossenes Jahr

- **WHEN** der Aboverlauf für den 31.12.2025 122 aktive Abos zeigt
- **THEN** steht bei «Aktive Abos» für 2025 der Wert 122

### Requirement: Hofprodukte

Für jedes Hofprodukt (Abo-Paket der Kategorie «Hofprodukte») SHALL ein Diagramm mit einer Linie je Abo-Typ die am Stichtag laufenden Bestandteile zählen. Es MUST nur Typen enthalten, die in einem der Jahre am Stichtag bezogen wurden; ohne solchen Typ entfällt das Diagramm. Neue Hofprodukte erscheinen ohne Anpassung.

#### Scenario: Neue Sorte

- **WHEN** ein neuer Typ im Paket «Mehl» erstmals bezogen wird
- **THEN** erscheint er als Linie im Diagramm zu «Mehl», in Vorjahren mit 0

### Requirement: Aboumsatz

Der Aboumsatz SHALL aus den Preisen der Typen der Kategorien «Gemüse» und «Hofprodukte» errechnet werden: je Monat Laufzeit ein Zwölftel des Jahrespreises, bis und mit dem Monat des Stichtags. Ein Probe-Typ MUST mit vollem Preis im Jahr seines Beginns zählen. Zuschläge mit Datum im Jahr bis Stichtag zählen voll, auch negative. Die Beschreibung MUST den Wert als Näherung ausweisen.

#### Scenario: Unterjähriger Beginn

- **GIVEN** ein Typ mit Jahrespreis 1200
- **WHEN** ein Abo damit vom 1.7. bis Jahresende läuft
- **THEN** trägt es 600 bei

#### Scenario: Rabatt

- **WHEN** zu einem Abo ein Zuschlag von -100 mit Datum im Jahr besteht
- **THEN** ist der Umsatz dieses Jahres um 100 tiefer

### Requirement: Laufzeit für den Umsatz

Für den Umsatz SHALL eine Aktivierung ab dem 16. erst ab dem Folgemonat zählen und eine Deaktivierung vor dem 15. nur bis Ende des Vormonats. Folgt auf einen regulären Gemüse-Bestandteil im selben Abo ein weiterer Gemüse-Bestandteil, MUST er bis zu dessen Beginn zählen, sodass ein Ferienstop den Umsatz nicht mindert.

#### Scenario: Ferienstop

- **GIVEN** ein Typ mit Jahrespreis 1200
- **WHEN** ein Abo damit vom 1.1. bis 31.3. und wieder vom 1.6. bis 31.12. läuft
- **THEN** trägt es 1200 bei

#### Scenario: Abweichendes Datum

- **WHEN** ein Bestandteil am 16.3. aktiviert wird und bis Jahresende läuft
- **THEN** zählen 9 Monate

### Requirement: Frühere Abo-Preise

Für ein Jahr, zu dem frühere Preise hinterlegt sind, SHALL der Umsatz mit diesen gerechnet werden, sonst mit dem aktuellen Preis des Typs. Hinterlegt sein MUST, dass bis und mit 2023 «Ganz» 1400 und «Halb» 900 Franken kostete.

#### Scenario: Jahr mit früherem Preis

- **WHEN** 2023 ein Abo «Ganz» das ganze Jahr lief
- **THEN** trägt es 1400 bei, 2024 dagegen den aktuellen Preis

#### Scenario: Preisänderung

- **GIVEN** für die Jahre bis und mit 2026 ist der bisherige Preis von «Halb» hinterlegt
- **WHEN** der Preis von «Halb» in der Datenverwaltung erhöht wird
- **THEN** bleibt der Umsatz der Jahre bis und mit 2026 unverändert

### Requirement: Geleistete Arbeitseinsätze

Als geleistet SHALL die Summe der Werte aller Zuweisungen auf nicht abgesagte Einsätze zählen, die zwischen dem 1.1. und dem Stichtag stattfinden. Für ein Jahr ohne erfassten Einsatz MUST es bei allen Kennzahlen zu Arbeitseinsätzen keinen Wert geben.

#### Scenario: Halber Einsatz

- **WHEN** ein Jahr eine Zuweisung mit Wert 1 und eine mit Wert 0.5 hat
- **THEN** beträgt der Wert 1.5

#### Scenario: Abgesagter Einsatz

- **WHEN** ein Einsatz mit Zuweisungen abgesagt ist
- **THEN** zählen diese nicht

### Requirement: Soll eines Abos

Das Soll eines Abos SHALL die Summe der benötigten Einsätze seiner Gemüse-Bestandteile sein, je anteilig nach Lauftagen zwischen 1.1. und Stichtag am ganzen Kalenderjahr, zuzüglich der Einsätze seiner Zuschläge mit Datum in diesem Zeitraum in voller Höhe. Es MUST mindestens null sein und auf ganze Einsätze gerundet werden (ab 0.5 auf). Eine Absenz senkt es nicht.

#### Scenario: Halbes Jahr

- **GIVEN** ein Typ mit 8 benötigten Einsätzen
- **WHEN** ein Abo damit vom 1.7. bis Jahresende läuft
- **THEN** beträgt sein Soll 4

#### Scenario: Negativer Zuschlag

- **WHEN** ein Abo mit Soll 4 einen Zuschlag mit -8 Einsätzen hat
- **THEN** beträgt sein Soll 0

### Requirement: Soll- und fehlende Arbeitseinsätze

«Soll» SHALL die Summe der Solls aller im Zeitraum gelaufenen Abos sein, «fehlend» die Summe ihrer Fehlbeträge. Der Fehlbetrag eines Abos ist Soll minus geleistete Einsätze der Personen, die ihm am Tag des Einsatzes angehörten, mindestens null und gerundet (ab 0.5 auf). Mehrleistung eines Abos MUST NOT den Rückstand eines anderen ausgleichen.

#### Scenario: Kein Ausgleich

- **GIVEN** zwei Abos mit Soll 4, eines mit 6 und eines mit 1 geleisteten Einsätzen
- **WHEN** die Seite geöffnet wird
- **THEN** beträgt das Soll 8, geleistet 7 und fehlend 3

#### Scenario: Unterjährig gekündigt

- **WHEN** ein Abo vor dem Stichtag endete
- **THEN** zählt es bei Soll und fehlend mit

### Requirement: Erfüllte Einsatzpflicht

Der Anteil SHALL die am Stichtag laufenden Abos mit Fehlbetrag null durch alle am Stichtag laufenden Abos mit Soll über null teilen, in Prozent mit einer Nachkommastelle. Ein am Stichtag endendes Abo läuft noch. Ohne bewertbares Abo MUST es keinen Wert geben.

#### Scenario: Kleiner Rest

- **WHEN** ein Abo mit Soll 4 insgesamt 3.75 Einsätze geleistet hat
- **THEN** gilt seine Pflicht als erfüllt

### Requirement: Samstagseinsätze

«Samstage mit Einsätzen» SHALL die Samstage bis zum Stichtag zählen, an denen mindestens eine Zuweisung auf einen nicht abgesagten Einsatz besteht, «Samstagseinsätze» diese Zuweisungen. Massgebend MUST das Datum in Schweizer Zeit sein.

#### Scenario: Zwei Einsätze am selben Samstag

- **WHEN** an einem Samstag am Vormittag 3 und am Nachmittag 2 Personen zugewiesen sind
- **THEN** zählen 1 Samstag und 5 Samstagseinsätze

#### Scenario: Unbesetzter Einsatz

- **WHEN** an einem Samstag ein Einsatz ohne Zuweisung ausgeschrieben war
- **THEN** zählt der Samstag nicht

### Requirement: Hinweis bei fehlenden Abo-Typen

Gibt es zu einer Korbgrösse oder zu einem früheren Preis keinen Abo-Typ mit dem hinterlegten Namen, oder fehlt eine der Kategorien «Gemüse» und «Hofprodukte», SHALL die Seite einen Hinweis mit dem fehlenden Namen zeigen, statt kommentarlos falsche Werte auszuweisen.

#### Scenario: Umbenannter Typ

- **WHEN** der Typ «Halb» in der Datenverwaltung umbenannt wurde
- **THEN** nennt ein Hinweis auf der Seite den fehlenden Typ «Halb»
