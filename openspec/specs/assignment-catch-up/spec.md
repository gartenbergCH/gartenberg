# assignment-catch-up Specification

## Purpose

Die Verwaltung sieht pro Jahr, welche Abos Arbeitseinsätze aus dem Vorjahr nachholen müssen und wie weit sie sind, und kann Nachholeinsätze ohne Umweg über die Datenverwaltung eintragen.

## Requirements

### Requirement: Nachholeinsatz
Als Nachholeinsatz SHALL jeder Abo-Bestandteil gelten, dessen Typ zum Paket «Einsatz nachholen» gehört. Er zählt für das Geschäftsjahr, in dem sein Deaktivierungsdatum liegt, ohne Deaktivierungsdatum für jedes Jahr ab der Aktivierung. Ein Bestandteil ohne Aktivierungsdatum oder mit gleichem Aktivierungs- und Deaktivierungsdatum MUST NOT zählen. Jeder Bestandteil entspricht einem nachzuholenden Einsatz.

#### Scenario: Ganzjähriger Bestandteil
- **GIVEN** ein Abo mit zwei Bestandteilen «Einsatz nachholen» vom 1.1.2026 bis 31.12.2026
- **WHEN** die Übersicht für 2026 aufgerufen wird
- **THEN** steht beim Abo die Anzahl 2
- **AND** für 2027 erscheint das Abo nicht

#### Scenario: Bereits im Vorjahr aktiviert
- **GIVEN** ein Abo mit einem Bestandteil «Einsatz nachholen» vom 26.12.2026 bis 31.12.2027
- **WHEN** die Übersicht für 2026 und für 2027 aufgerufen wird
- **THEN** erscheint das Abo nur für 2027

#### Scenario: Bestandteil ohne Deaktivierungsdatum
- **GIVEN** ein Abo mit einem Bestandteil «Einsatz nachholen» ab 1.1.2025 ohne Deaktivierungsdatum
- **WHEN** die Übersicht für 2025 und für 2026 aufgerufen wird
- **THEN** erscheint das Abo in beiden Jahren

#### Scenario: Bestandteil ohne Aktivierung
- **GIVEN** ein Abo, dessen einziger Bestandteil «Einsatz nachholen» kein Aktivierungsdatum hat
- **WHEN** die Übersicht aufgerufen wird
- **THEN** erscheint das Abo nicht

#### Scenario: Sofort wieder deaktivierter Bestandteil
- **GIVEN** ein Abo, dessen einziger Bestandteil «Einsatz nachholen» am selben Tag aktiviert und deaktiviert wurde
- **WHEN** die Übersicht für dieses Jahr aufgerufen wird
- **THEN** erscheint das Abo nicht

### Requirement: Menüpunkt und Zugriff
Das Adminmenü SHALL unter «Arbeitseinsätze» den Punkt «Nachholen» anzeigen, der auf die Übersicht führt. Menüpunkt und Seite MUST dieselbe Berechtigung verlangen wie die bestehende Einsatzübersicht (Arbeitseinsätze ansehen oder ändern).

#### Scenario: Berechtigte Person
- **WHEN** eine Person mit der Berechtigung, Arbeitseinsätze anzusehen, die Seite über das Menü öffnet
- **THEN** sieht sie die Übersicht
- **AND** das Untermenü «Arbeitseinsätze» ist aufgeklappt

#### Scenario: Person ohne Berechtigung
- **WHEN** ein eingeloggtes Mitglied ohne diese Berechtigung die Adresse der Seite aufruft
- **THEN** wird der Zugriff verweigert

### Requirement: Jahresauswahl
Die Übersicht SHALL jedes Geschäftsjahr vom ältesten mit einem Nachholeinsatz bis zum aktuellen zur Auswahl anbieten, dazu das nächste, wenn ein Nachholeinsatz mit Deaktivierungsdatum in diesem Jahr besteht. Vorausgewählt MUST das aktuelle Jahr sein. Ein nicht angebotenes oder ungültiges Jahr in der Adresse MUST zum aktuellen Jahr führen.

#### Scenario: Standardauswahl
- **GIVEN** der älteste Nachholeinsatz gilt für 2024 und das aktuelle Jahr ist 2026
- **WHEN** die Seite ohne Jahr geöffnet wird
- **THEN** stehen 2024, 2025 und 2026 zur Auswahl und 2026 ist gewählt

#### Scenario: Nächstes Jahr mit Eintrag
- **GIVEN** das aktuelle Jahr ist 2026 und ein Nachholeinsatz für 2027 ist eingetragen
- **WHEN** die Seite ohne Jahr geöffnet wird
- **THEN** steht auch 2027 zur Auswahl und 2026 ist gewählt

#### Scenario: Noch keine Nachholeinsätze
- **WHEN** die Seite geöffnet wird und kein Nachholeinsatz besteht
- **THEN** steht nur das aktuelle Jahr zur Auswahl und ein Hinweis sagt, dass niemand Einsätze nachholen muss

#### Scenario: Ungültiges Jahr
- **WHEN** die Seite mit dem Jahr «abc» oder 1900 in der Adresse aufgerufen wird
- **THEN** zeigt sie das aktuelle Jahr

### Requirement: Eine Zeile pro Abo
Die Übersicht SHALL für das gewählte Jahr genau die Abos mit mindestens einem Nachholeinsatz zeigen, je Abo eine Zeile, auch wenn das Abo inzwischen gekündigt oder deaktiviert ist. Eine Zeile MUST die Personen des Abos, den Abo-Status mit Link auf das Abo in der Datenverwaltung, die Anzahl nachzuholender, geleisteter und benötigter Einsätze sowie den Status enthalten.

#### Scenario: Abo mit zwei Personen
- **GIVEN** ein Abo mit Hauptbezügerin und Mitbezüger und einem Nachholeinsatz für 2026
- **WHEN** die Übersicht für 2026 aufgerufen wird
- **THEN** steht das Abo in einer einzigen Zeile, mit der Hauptbezügerin und dem einblendbaren Mitbezüger

#### Scenario: Abo ohne Nachholeinsatz
- **GIVEN** ein Abo mit zu wenig geleisteten Einsätzen, aber ohne Nachholeinsatz
- **WHEN** die Übersicht aufgerufen wird
- **THEN** erscheint es nicht

### Requirement: Link auf die Account-Seite
Der Name jeder Person SHALL auf ihre Account-Seite in der Verwaltung (`/manage/account/<Id>`) verlinken. Fehlt der betrachtenden Person die Berechtigung, Mitglieder anzusehen, MUST der Name ohne Link erscheinen.

#### Scenario: Name als Link
- **WHEN** eine Person mit der Berechtigung, Mitglieder anzusehen, auf den Namen des Mitglieds mit der Id 29 klickt
- **THEN** öffnet sich `/manage/account/29`

#### Scenario: Ohne Berechtigung für Mitglieder
- **WHEN** eine Person die Übersicht ohne Berechtigung für Mitglieder öffnet
- **THEN** sieht sie die Namen ohne Link

### Requirement: Geleistete und benötigte Einsätze
«Benötigt» SHALL das gesamte Soll des Abos im Jahr sein, einschliesslich der Nachholeinsätze, wie in der bestehenden Einsatzübersicht. «Geleistet» SHALL die Einsätze aller Personen des Abos im Jahr bis und mit heute zählen, nach derselben Zählregel. Einsätze des Jahres nach heute MUST getrennt als «angemeldet» erscheinen und MUST NOT als geleistet zählen.

#### Scenario: Soll enthält Nachholeinsätze
- **GIVEN** ein ganzjähriges Abo mit 4 Einsätzen Soll und einem Nachholeinsatz
- **WHEN** die Übersicht für das Jahr aufgerufen wird
- **THEN** steht bei «Benötigt» 5 und bei «Nachzuholen» 1

#### Scenario: Künftige Anmeldung
- **GIVEN** ein Abo mit 2 vergangenen Einsätzen und einer Anmeldung für einen Einsatz nächsten Monat im selben Jahr
- **WHEN** die Übersicht für das aktuelle Jahr aufgerufen wird
- **THEN** stehen 2 Einsätze als geleistet und 1 als angemeldet

### Requirement: Status mit Legende
Jede Zeile SHALL genau einen Status als farbigen Punkt zeigen: grün, wenn alle benötigten Einsätze geleistet sind; sonst gelb, wenn mindestens so viele Einsätze geleistet sind, wie nachzuholen waren; sonst rot. Eine Legende MUST die drei Farben erklären. Der Status MUST auch ohne Farbe als Text erkennbar sein, und die Tabelle MUST sich danach sortieren lassen.

#### Scenario: Grün
- **GIVEN** ein Abo mit 5 benötigten, davon 1 nachzuholenden Einsatz, und 5 geleisteten
- **WHEN** die Übersicht aufgerufen wird
- **THEN** ist der Status grün

#### Scenario: Gelb
- **GIVEN** dasselbe Abo mit 1 geleisteten Einsatz
- **WHEN** die Übersicht aufgerufen wird
- **THEN** ist der Status gelb

#### Scenario: Rot
- **GIVEN** dasselbe Abo mit 0.5 geleisteten Einsätzen
- **WHEN** die Übersicht aufgerufen wird
- **THEN** ist der Status rot

#### Scenario: Nur angemeldet
- **GIVEN** dasselbe Abo ohne geleistete, aber mit 5 angemeldeten Einsätzen
- **WHEN** die Übersicht aufgerufen wird
- **THEN** ist der Status rot

#### Scenario: Nach Status sortieren
- **GIVEN** die Übersicht enthält ein Abo mit Status rot und eines mit Status gelb
- **WHEN** nach dem Status sortiert wird
- **THEN** steht rot vor gelb, bei umgekehrter Sortierung gelb vor rot

### Requirement: Nachholeinsätze eintragen
Die Seite SHALL ein Formular anbieten, um einer Person für das aktuelle oder nächste Geschäftsjahr 1 bis 10 Nachholeinsätze einzutragen. Das System MUST so viele Bestandteile zusätzlich zu bestehenden am Abo der Person anlegen, entweder alle oder keinen. Danach zeigt die Seite die Übersicht des gewählten Jahres und eine Meldung mit Person, Jahr, Anzahl neu und Anzahl insgesamt.

#### Scenario: Zwei Einsätze fürs nächste Jahr
- **GIVEN** das aktuelle Jahr ist 2026 und eine Person hat ein laufendes Abo ohne Nachholeinsatz
- **WHEN** für sie 2 Einsätze für 2027 eingetragen werden
- **THEN** hat ihr Abo zwei neue Nachholeinsätze
- **AND** die Übersicht für 2027 zeigt das Abo mit der Anzahl 2

#### Scenario: Weitere Einsätze
- **GIVEN** ein Abo mit einem Nachholeinsatz für 2026
- **WHEN** für die Person ein weiterer für 2026 eingetragen wird
- **THEN** zeigt die Übersicht die Anzahl 2 und die Meldung nennt 1 neu und 2 insgesamt

#### Scenario: Mitbezüger
- **WHEN** für einen Mitbezüger ein Einsatz eingetragen wird
- **THEN** wird er am gemeinsamen Abo eingetragen

#### Scenario: Ungültige Eingabe
- **WHEN** die Anzahl 0 oder 11 ist oder die Person fehlt
- **THEN** wird nichts eingetragen und am betroffenen Feld steht eine Fehlermeldung

### Requirement: Gültigkeit eingetragener Nachholeinsätze
Ein eingetragener Nachholeinsatz SHALL vom ersten bis zum letzten Tag des gewählten Geschäftsjahres gelten, begrenzt auf die Laufzeit des Abos, und bereits auf dieses Ende gekündigt sein, damit er im Folgejahr nicht nochmals zählt. Deckt er wegen der Laufzeit nicht das ganze Jahr ab, MUST die Meldung darauf hinweisen, dass das Soll nur anteilig steigt.

#### Scenario: Ganzes Jahr
- **WHEN** für eine Person mit durchgehendem Abo ein Einsatz für 2027 eingetragen wird
- **THEN** hat der Bestandteil Aktivierungsdatum 1.1.2027, Deaktivierungsdatum 31.12.2027 und als Kündigungsdatum den heutigen Tag
- **AND** das Soll des Abos ist 2027 um 1 höher und 2028 unverändert

#### Scenario: Abo beginnt während des Jahres
- **GIVEN** ein Abo, das am 1.7.2026 aktiviert wurde
- **WHEN** ein Einsatz für 2026 eingetragen wird
- **THEN** beginnt der Bestandteil am 1.7.2026 und die Meldung weist auf das anteilige Soll hin

### Requirement: Eindeutiges Abo
Das Eintragen SHALL nur möglich sein, wenn die Person im gewählten Jahr genau ein aktiviertes Abo hat, dem sie angehört und das weder vor Jahresbeginn endet noch bereits beendet ist. Sonst MUST das System das Eintragen mit einer Meldung ablehnen, die den Grund nennt. Bei mehreren Abos MUST die Meldung auf die Datenverwaltung verweisen.

#### Scenario: Kein laufendes Abo
- **WHEN** für eine Person, deren Abo auf Ende 2026 deaktiviert oder gekündigt ist, ein Einsatz für 2027 eingetragen wird
- **THEN** wird nichts eingetragen und die Meldung nennt das fehlende Abo im Jahr 2027

#### Scenario: Abo im laufenden Jahr bereits beendet
- **GIVEN** das einzige Abo einer Person wurde im laufenden Jahr vor heute deaktiviert
- **WHEN** für sie ein Einsatz für das laufende Jahr eingetragen wird
- **THEN** wird nichts eingetragen und die Meldung nennt das fehlende Abo

#### Scenario: Abowechsel im laufenden Jahr
- **GIVEN** das bisherige Abo einer Person endete im laufenden Jahr vor heute und ihr neues Abo läuft
- **WHEN** für sie ein Einsatz für das laufende Jahr eingetragen wird
- **THEN** wird er am neuen Abo eingetragen

#### Scenario: Mehrere Abos
- **GIVEN** eine Person gehört im gewählten Jahr zu zwei aktivierten Abos, von denen noch keines beendet ist
- **WHEN** für sie ein Einsatz eingetragen wird
- **THEN** wird nichts eingetragen und die Meldung verweist auf die Datenverwaltung

### Requirement: Berechtigung zum Eintragen
Das Formular SHALL nur Personen angezeigt werden, die zusätzlich zum Zugriff auf die Übersicht Abo-Bestandteile hinzufügen dürfen. Ohne diese Berechtigung MUST das Eintragen auch bei direktem Absenden verweigert werden.

#### Scenario: Nur Leserecht
- **WHEN** eine Person nur Arbeitseinsätze ansehen darf
- **THEN** sieht sie die Übersicht ohne Formular
- **AND** ein direktes Absenden der Formulardaten wird verweigert und trägt nichts ein

### Requirement: Fehlende Konfiguration
Gibt es im Paket «Einsatz nachholen» nicht genau einen Abo-Typ mit einem benötigten Einsatz, SHALL die Seite anstelle des Formulars einen Hinweis zeigen, was in der Datenverwaltung zu korrigieren ist. Die Übersicht MUST weiterhin funktionieren.

#### Scenario: Paket fehlt
- **GIVEN** es gibt kein Paket «Einsatz nachholen»
- **WHEN** eine berechtigte Person die Seite öffnet
- **THEN** sieht sie die leere Übersicht und den Hinweis auf das fehlende Paket
