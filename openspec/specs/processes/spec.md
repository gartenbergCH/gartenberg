# processes Specification

## Purpose

Mehrstufige Abläufe rund um Mitglieder, Abos und Anteilscheine gehen nicht vergessen: Zuständige sehen je Prozess, was erledigt ist, was als Nächstes ansteht und bis wann, und führen ihn bis zum Abschluss.

## Requirements

### Requirement: Zugriff nur mit ausdrücklicher Zuweisung
Menüpunkt, Seiten und Handlungen der Prozesse SHALL ausschliesslich aktiven Mitgliedern mit aktivem Konto offenstehen, denen «Prozesse bearbeiten» am Benutzer oder über eine Gruppe zugewiesen ist. Superuser ohne Zuweisung MUST wie alle anderen abgewiesen werden. Prozesse MUST NOT in der Datenverwaltung einsehbar sein.

#### Scenario: Zugewiesen über eine Gruppe
- **GIVEN** Anna ist in einer Gruppe mit «Prozesse bearbeiten»
- **WHEN** sie das Menü «Prozesse» öffnet
- **THEN** sieht sie die Übersicht

#### Scenario: Superuser ohne Zuweisung
- **GIVEN** ein Superuser, dem die Berechtigung nicht zugewiesen ist
- **WHEN** er die Adresse der Übersicht oder eines Prozesses aufruft oder eine Handlung absendet
- **THEN** wird der Zugriff verweigert, und der Menüpunkt fehlt

#### Scenario: Superuser mit Zuweisung
- **GIVEN** demselben Superuser wird die Berechtigung zugewiesen
- **WHEN** er die Übersicht aufruft
- **THEN** sieht er sie

#### Scenario: Nicht angemeldet
- **WHEN** jemand ohne Anmeldung einen Link auf einen Prozess öffnet
- **THEN** führt er zur Anmeldung und danach auf den Prozess

### Requirement: Übersicht
Die Übersicht SHALL laufende und beendete Prozesse getrennt zeigen, je mit Art, Person, zuständiger Person, Fortschritt und Beginn. Laufende MUST ihre offenen Schritte mit Fälligkeit zeigen, überfällige hervorgehoben, die früheste Fälligkeit zuerst. Beendete MUST Ende und Ausgang (abgeschlossen oder abgebrochen) zeigen.

#### Scenario: Zwei Schritte gleichzeitig offen
- **GIVEN** ein Prozess mit zwei offenen und drei erledigten von sechs zutreffenden Schritten
- **WHEN** die Übersicht geöffnet wird
- **THEN** zeigt die Zeile beide offenen Schritte mit Fälligkeit und den Fortschritt «3 / 6»

#### Scenario: Überfällig
- **GIVEN** ein offener Schritt, der heute fällig ist
- **WHEN** die Übersicht geöffnet wird
- **THEN** ist er als überfällig hervorgehoben

#### Scenario: Noch keine Prozesse
- **WHEN** es keinen Prozess gibt
- **THEN** zeigt die Seite einen Hinweis statt leerer Tabellen

### Requirement: Filter der Übersicht
Die Übersicht SHALL sich nach Prozessart, Name der Person und Zuständigkeit (eine Person, «mir zugewiesen», «nicht zugewiesen») filtern lassen. Filter MUST gemeinsam wirken und in der Adresse stehen. Ein unbekannter Filterwert MUST wie «alle» wirken.

#### Scenario: Kombiniert
- **WHEN** nach einer Prozessart und «nicht zugewiesen» gefiltert wird
- **THEN** zeigen beide Listen nur Prozesse, die beides erfüllen

#### Scenario: Veraltetes Lesezeichen
- **WHEN** die Adresse eine nicht mehr vorhandene Prozessart nennt
- **THEN** zeigt die Übersicht alle Prozesse

### Requirement: Ansicht eines Prozesses
Die Ansicht eines Prozesses SHALL Person, zuständige Person, die Informationen der Prozessart mit Links und, solange er läuft, das Ablaufdiagramm mit dem aktuellen Stand zeigen. Je Schritt MUST sie Bezeichnung, Anleitung, Stand, Fälligkeit, Informationen, Links und bei erledigten Zeitpunkt, Weg, Person, Ausgang, Angaben und Notiz zeigen.

#### Scenario: Erledigter und offener Schritt
- **GIVEN** Anna erledigte den ersten Schritt mit einer Notiz, der zweite ist offen
- **WHEN** der Prozess geöffnet wird
- **THEN** stehen beim ersten Zeitpunkt, «von Hand», Anna und die Notiz, beim zweiten Anleitung, Fälligkeit und mögliche Handlungen

#### Scenario: Prozess nicht mehr vorhanden
- **WHEN** ein Link auf einen gelöschten Prozess geöffnet wird
- **THEN** erscheint die Übersicht mit einem Hinweis

#### Scenario: Mitglied gelöscht
- **GIVEN** das Mitglied eines Prozesses wurde gelöscht
- **WHEN** der Prozess geöffnet wird
- **THEN** zeigt er weiterhin dessen Namen

### Requirement: Ablaufdiagramme
Die Seite «Abläufe» SHALL jede vorhandene Prozessart als Diagramm zeigen, abgeleitet aus derselben Definition, nach der die Prozesse laufen. Ein Pfeil MUST von jeder Voraussetzung zum abhängigen Schritt führen, unabhängige Schritte MUST untereinander stehen. Automatisch erkannte und nur in bestimmten Fällen zutreffende Schritte MUST gekennzeichnet sein.

#### Scenario: Verzweigung
- **GIVEN** eine Prozessart, bei der nach einem Entscheid einer von zwei Schritten folgt
- **WHEN** die Seite geöffnet wird
- **THEN** stehen beide Schritte untereinander, je mit einem Pfeil vom Entscheid und ihrer Bedingung

#### Scenario: Stand eines Prozesses
- **WHEN** ein laufender Prozess geöffnet wird
- **THEN** unterscheidet sein Diagramm erledigte, offene, wartende und nicht zutreffende Schritte, auch ohne Farbe erkennbar

### Requirement: Freigabe der Schritte
Ein Schritt SHALL offen sein, sobald alle seine Voraussetzungen erledigt sind oder nicht zutreffen, vorher wartet er. Schritte ohne gemeinsame Abhängigkeit MUST gleichzeitig offen sein können. Nur offene Schritte MUST sich erledigen lassen.

#### Scenario: Zwei Voraussetzungen
- **GIVEN** ein Schritt mit zwei Voraussetzungen, von denen eine erledigt ist
- **WHEN** die zweite erledigt wird
- **THEN** ist der Schritt offen

#### Scenario: Wartender Schritt
- **WHEN** eine Erledigung für einen wartenden Schritt abgesendet wird
- **THEN** wird sie abgewiesen, und der Prozess bleibt unverändert

### Requirement: Bedingte Schritte
Ein Schritt mit Bedingung SHALL nur gelten, wenn sie zutrifft, zum Beispiel bei einem bestimmten Ausgang eines früheren Schritts. Sonst MUST er als nicht zutreffend gelten und weder die folgenden Schritte noch den Abschluss aufhalten. Solange er nicht erledigt ist, MUST die Bedingung bei jeder Änderung neu beurteilt werden.

#### Scenario: Entscheid
- **GIVEN** nach dem Entscheid «Verlängern» folgt «Umwandeln», nach «Nicht verlängern» folgt «Beenden»
- **WHEN** «Verlängern» gewählt wird
- **THEN** ist «Umwandeln» offen, «Beenden» nicht zutreffend

#### Scenario: Bedingung ändert sich
- **GIVEN** ein nicht zutreffender Schritt in einem laufenden Prozess
- **WHEN** seine Bedingung durch eine neue Angabe zutrifft
- **THEN** gilt er wieder

### Requirement: Erledigen von Hand
Ein Schritt SHALL sich von Hand erledigen lassen, sofern seine Definition es vorsieht, mit freiwilliger Notiz. Zeitpunkt und Name der Person MUST festgehalten werden. Sieht der Schritt mehrere Ausgänge vor, MUST einer gewählt werden; verlangt ein Ausgang eine Begründung, MUST sie vorhanden sein.

#### Scenario: Ohne Ausgang
- **GIVEN** ein Schritt mit den Ausgängen «Reduktion» und «Erhöhung»
- **WHEN** er ohne Wahl abgesendet wird
- **THEN** bleibt er offen, und die Seite verlangt die Wahl

#### Scenario: Ausnahme eines automatischen Schritts
- **GIVEN** ein nur automatisch erkannter Schritt mit dem Ausgang «Auszahlung nicht möglich», der eine Begründung verlangt
- **WHEN** der Ausgang mit Begründung gewählt wird
- **THEN** ist der Schritt von Hand erledigt, und die Begründung steht am Schritt

#### Scenario: Nur automatisch
- **WHEN** ein nur automatisch erkannter Schritt ohne Ausgänge offen ist
- **THEN** bietet die Seite keine Erledigung von Hand an

### Requirement: Angaben zu einem Schritt
Ein Schritt SHALL eigene Eingabefelder mit Prüfung vorsehen können. Ungültige Eingaben MUST mit Fehlermeldung am Feld abgewiesen werden. Angaben MUST sich speichern lassen, ohne den Schritt zu erledigen, und MUST Bedingungen, Fälligkeiten und Mails des Prozesses beeinflussen können.

#### Scenario: Ungültige Zahl
- **WHEN** im Feld «Fehlende Einsätze» −1 steht
- **THEN** bleibt der Schritt offen, und das Feld zeigt den Fehler samt Eingabe

#### Scenario: Zwischenstand
- **WHEN** eine Angabe gespeichert wird, ohne zu erledigen
- **THEN** bleibt der Schritt offen und zeigt sie beim nächsten Öffnen

### Requirement: Hindernis
Nennt die Definition ein Hindernis, weil in den Betriebsdaten etwas fehlt, SHALL die Seite es am Schritt zeigen. Solange es besteht, MUST sich der Schritt weder erledigen noch seine Mail versenden lassen.

#### Scenario: Datum fehlt noch
- **GIVEN** die Bestätigungsmail setzt das Kündigungsdatum am Anteilschein voraus, und es fehlt
- **WHEN** der Schritt geöffnet oder seine Mail trotzdem abgesendet wird
- **THEN** nennt die Seite das fehlende Datum, und es geht keine Mail hinaus

### Requirement: Automatische Erkennung
Ein offener Schritt, dessen Ergebnis in den Betriebsdaten ablesbar ist, SHALL ohne Zutun als «automatisch erkannt» erledigt werden, beim Öffnen der Übersicht oder des Prozesses, nach jeder Handlung und stündlich. Wartende Schritte MUST NOT vorzeitig und erledigte MUST NOT erneut beurteilt werden.

#### Scenario: Abo aktiviert
- **GIVEN** der offene Schritt «Abo aktivieren»
- **WHEN** das Abo aktiviert und danach der Prozess geöffnet wird
- **THEN** ist der Schritt automatisch erkannt erledigt, und der nächste ist offen

#### Scenario: Mehrere auf einmal
- **GIVEN** zwei aufeinanderfolgende Schritte sind in den Betriebsdaten bereits erfüllt
- **WHEN** der Prozess geöffnet wird
- **THEN** sind beide erledigt

#### Scenario: Von Hand erledigt
- **GIVEN** ein erkennbarer Schritt wurde von Hand erledigt
- **WHEN** sein Ergebnis später in den Betriebsdaten erscheint
- **THEN** bleiben Zeitpunkt und Person unverändert

### Requirement: Fälligkeit
Die Fälligkeit eines Schritts SHALL sich aus der Regel seiner Definition ergeben und Änderungen der Betriebsdaten folgen. Ohne eigene Regel MUST er 7 Tage nach seiner Freigabe fällig sein; eine Definition MUST auch Schritte ohne Fälligkeit vorsehen können. Überfällig ist ein offener Schritt ab dem Tag der Fälligkeit, in Schweizer Zeit.

#### Scenario: Datum verschiebt sich
- **GIVEN** ein Schritt ist 15 Tage vor Ende des Probeabos fällig
- **WHEN** das Ende um einen Monat verschoben wird
- **THEN** verschiebt sich die Fälligkeit mit

#### Scenario: Ohne eigene Regel
- **WHEN** ein Schritt ohne Regel am 3.5. offen wird
- **THEN** ist er am 10.5. fällig

### Requirement: Eigene Frist
An einem nicht erledigten Schritt SHALL sich eine eigene Frist setzen und wieder entfernen lassen. Sie MUST der Regel vorgehen und als eigene Frist erkennbar sein.

#### Scenario: Aufschieben
- **GIVEN** ein heute fälliger Schritt
- **WHEN** die Frist auf nächsten Monat gesetzt wird
- **THEN** ist er nicht mehr überfällig und wird bis dahin nicht gemeldet

#### Scenario: Frist entfernen
- **WHEN** die eigene Frist entfernt wird
- **THEN** gilt wieder das Datum der Regel

### Requirement: Wieder öffnen
In einem laufenden Prozess SHALL sich ein von Hand oder durch eine Mail erledigter Schritt wieder öffnen lassen. Angaben und Notiz MUST als Vorgabe erhalten bleiben, der Ausgang MUST entfallen. Bereits erledigte Folgeschritte MUST erledigt bleiben.

#### Scenario: Falscher Entscheid
- **GIVEN** versehentlich wurde «Nicht verlängern» gewählt, der Folgeschritt ist noch offen
- **WHEN** der Entscheid wieder geöffnet wird
- **THEN** ist er offen, und beide Folgeschritte warten

### Requirement: Zuweisung
Ein laufender Prozess SHALL sich jeder Person zuweisen lassen, die Zugriff auf die Prozesse hat, und niemandem sonst; die Zuweisung lässt sich aufheben. Neue Prozesse MUST nicht zugewiesen sein. Verliert die zuständige Person den Zugriff, MUST der Prozess als nicht zugewiesen gelten.

#### Scenario: Auswahl
- **GIVEN** Anna und Beat haben «Prozesse bearbeiten», ein Superuser nicht
- **WHEN** die Auswahl geöffnet wird
- **THEN** enthält sie Anna und Beat, den Superuser nicht

#### Scenario: Unzulässige Person
- **WHEN** eine Zuweisung an eine Person ohne Zugriff abgesendet wird
- **THEN** wird sie abgewiesen

#### Scenario: Zugriff entzogen
- **GIVEN** ein Beat zugewiesener Prozess
- **WHEN** Beat die Berechtigung entzogen wird
- **THEN** erscheint der Prozess unter «nicht zugewiesen»

### Requirement: Abschluss und Abbruch
Ein Prozess SHALL von selbst abgeschlossen sein, sobald jeder Schritt erledigt oder nicht zutreffend ist. Von Hand MUST er sich nur mit Begründung abbrechen lassen. Fällt sein Anlass in den Betriebsdaten weg, MUST er mit dem Grund von selbst abgebrochen werden. Beendete Prozesse MUST unveränderlich bleiben.

#### Scenario: Letzter Schritt
- **WHEN** der letzte offene Schritt erledigt wird und kein anderer wartet
- **THEN** ist der Prozess abgeschlossen

#### Scenario: Kündigung zurückgezogen
- **GIVEN** ein laufender Prozess zu einer Kündigung
- **WHEN** die Kündigung zurückgezogen und danach der Prozess geöffnet wird
- **THEN** ist er abgebrochen und nennt den Grund

#### Scenario: Ohne Begründung
- **WHEN** ein Abbruch ohne Begründung abgesendet wird
- **THEN** läuft der Prozess weiter

### Requirement: Beendeten Prozess löschen
Ein beendeter Prozess SHALL sich nach einer Rückfrage endgültig löschen lassen, samt Schritten und Mailvermerken; ein laufender MUST NOT gelöscht werden. Die Rückfrage MUST darauf hinweisen, dass er neu startet, falls sein Anlass weiterhin besteht.

#### Scenario: Fälschlich abgebrochen
- **GIVEN** ein abgebrochener Prozess, dessen Anlass weiterhin besteht
- **WHEN** er gelöscht wird und die stündliche Aufgabe läuft
- **THEN** gibt es einen neuen Prozess dazu

#### Scenario: Laufender Prozess
- **WHEN** das Löschen eines laufenden Prozesses abgesendet wird
- **THEN** bleibt er bestehen

### Requirement: Gleichzeitige Bearbeitung
Handlungen am selben Prozess SHALL nacheinander auf dem jeweils aktuellen Stand gelten. Passt eine Handlung nicht mehr dazu, MUST sie mit einem Hinweis abgewiesen werden und das bereits Erfasste erhalten bleiben.

#### Scenario: Zwei Personen
- **GIVEN** Anna und Beat haben denselben offenen Schritt vor sich
- **WHEN** zuerst Anna und dann Beat ihn erledigt
- **THEN** bleibt Annas Erledigung bestehen, und Beat sieht einen Hinweis

### Requirement: Geänderte Definition
Ändert eine neue Version den Ablauf einer Prozessart, SHALL ein laufender Prozess sofort dem neuen Ablauf folgen: Neue Schritte kommen dazu, entfernte offene entfallen, erledigte bleiben sichtbar. Beendete Prozesse MUST beendet und mit ihren erledigten Schritten lesbar bleiben.

#### Scenario: Neuer Schritt
- **GIVEN** ein laufender und ein abgeschlossener Prozess derselben Art
- **WHEN** die Art einen zusätzlichen Schritt erhält
- **THEN** hat ihn der laufende, der abgeschlossene bleibt abgeschlossen

### Requirement: Fehlerhafte Definition
Eine Definition mit doppelten Schritten, unbekannten oder nicht vorangehenden Voraussetzungen oder nicht definierten Mails SHALL den Start der Anwendung mit einer Meldung verhindern, die Prozessart und Schritt nennt.

#### Scenario: Unbekannte Voraussetzung
- **WHEN** ein Schritt auf einen nicht vorhandenen verweist
- **THEN** startet die Anwendung nicht und nennt beide

### Requirement: Beispielprozess
Ein Beispielprozess SHALL alle Möglichkeiten der Grundlage zeigen: Verzweigung, parallele Schritte, Angaben, automatische Erkennung und Mail. Er MUST nur vorhanden sein, wenn er ausdrücklich eingeschaltet ist, und MUST in der Produktion ausgeschaltet sein.

#### Scenario: Demo
- **WHEN** die Instanz mit Demodaten startet und die stündliche Aufgabe läuft
- **THEN** gibt es mindestens einen Beispielprozess

#### Scenario: Produktion
- **WHEN** die Anwendung ohne diese Einstellung läuft
- **THEN** zeigen weder «Abläufe» noch Mailvorlagen den Beispielprozess, und es startet keiner
