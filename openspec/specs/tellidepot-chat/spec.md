# tellidepot-chat Specification

## Purpose

Die Teilnehmenden des WhatsApp-Chats im Depot Aarau Telli bleiben deckungsgleich mit den Mitgliedern des Depots und ihren Nummern: Die zuständigen Personen sehen offene Mutationen, werden täglich daran erinnert und bestätigen, was sie im Chat erledigt haben.

## Requirements

### Requirement: Menüeintrag und Zugriff
Das Adminmenü SHALL unter «Depots» den Eintrag «Tellidepot» genau dann anzeigen, wenn die Person die Berechtigung «Tellidepot verwalten» hat. Seite und Bestätigungen MUST dieselbe Berechtigung verlangen. juntagricos bestehende Einträge für Depot-Koordinierende MUST im selben Menü erhalten bleiben; ohne einen einzigen Eintrag MUST «Depots» fehlen.

#### Scenario: Berechtigte Person
- **WHEN** eine Person mit der Berechtigung «Tellidepot verwalten» den Eintrag «Tellidepot» im Menü «Depots» öffnet
- **THEN** sieht sie die Seite
- **AND** das Menü «Depots» ist aufgeklappt

#### Scenario: Superuser
- **WHEN** ein Superuser ohne zugewiesene Berechtigung das Adminmenü sieht
- **THEN** enthält es «Tellidepot», und die Seite lässt sich öffnen

#### Scenario: Ohne Berechtigung
- **WHEN** ein Mitglied ohne die Berechtigung und ohne Depotkoordination die Adresse der Seite aufruft oder eine Bestätigung absendet
- **THEN** wird der Zugriff verweigert und nichts geändert
- **AND** sein Menü enthält keinen Punkt «Depots»

#### Scenario: Koordination eines anderen Depots
- **GIVEN** eine Person koordiniert das Depot Frick und hat die Berechtigung nicht
- **WHEN** sie das Adminmenü sieht
- **THEN** enthält «Depots» die Abos ihres Depots, aber nicht «Tellidepot»

#### Scenario: Koordination und Berechtigung
- **GIVEN** eine Person koordiniert das Depot Frick und hat die Berechtigung
- **WHEN** sie das Adminmenü sieht
- **THEN** enthält es genau einen Punkt «Depots» mit beiden Einträgen

### Requirement: Zugehörigkeit zum Depot
Zum Tellidepot SHALL gehören, wer heute eine laufende Abo-Mitgliedschaft in einem laufenden Abo mit dem Depot Aarau Telli hat, Hauptbezüger wie Mitbezüger. Der erste und der letzte Tag von Mitgliedschaft und Abo zählen dazu. Eine Absenz des Abos MUST NOT daran etwas ändern.

#### Scenario: Mitbezüger
- **GIVEN** ein laufendes Abo im Depot Aarau Telli mit zwei Personen
- **WHEN** die Seite geöffnet wird
- **THEN** stehen beide Personen darauf

#### Scenario: Letzter Tag
- **GIVEN** eine Abo-Mitgliedschaft mit dem heutigen Tag als Austrittsdatum
- **WHEN** die Seite heute und morgen geöffnet wird
- **THEN** gehört die Person heute noch zum Depot und morgen nicht mehr

#### Scenario: Ferienstop als Absenz
- **GIVEN** ein laufendes Abo im Depot Aarau Telli mit einer Absenz über den heutigen Tag
- **WHEN** die Seite geöffnet wird
- **THEN** gehören seine Personen weiterhin zum Depot

#### Scenario: Wechsel des Depots
- **GIVEN** ein Abo, dessen Wechsel vom Depot Aarau Telli nach Frick erst gemeldet ist
- **WHEN** die Seite vor und nach dem Anwenden des Wechsels geöffnet wird
- **THEN** gehören seine Personen vorher noch zum Depot und nachher nicht mehr

### Requirement: Pausierende Mitglieder
Als pausierend SHALL gelten, wer nicht zum Depot gehört, aber eine Abo-Mitgliedschaft im Depot Aarau Telli hat, die erst nach heute beginnt. Wer pausiert und im Chat eingetragen oder als «Kein WhatsApp» markiert ist, MUST mit dem letzten Tag der Pause aufgeführt und nicht zum Austragen gemeldet werden. Wer pausiert und weder das eine noch das andere ist, MUST fehlen.

#### Scenario: Unterbruch mit neuer Mitgliedschaft
- **GIVEN** eine eingetragene Person, deren Mitgliedschaft im November endete und deren nächste am 1. März beginnt
- **WHEN** die Seite im Januar geöffnet wird
- **THEN** steht sie als «Eingetragen» mit «Pause bis» zum letzten Februartag darauf

#### Scenario: Künftiges Neumitglied
- **GIVEN** eine Person ohne Chat-Eintrag, deren erstes Abo im Depot Aarau Telli nächsten Monat beginnt
- **WHEN** die Seite heute geöffnet wird
- **THEN** fehlt die Person
- **AND** ab Beginn des Abos ist sie als einzutragen aufgeführt

### Requirement: Chatstatus
Die Seite SHALL jeder Person des Depots genau einen Status zuweisen: «Einzutragen» ohne Bestätigung, «Eingetragen» nach bestätigtem Eintragen, «Nummer geändert», wenn die WhatsApp-Nummer nicht mehr der eingetragenen entspricht, und «Kein WhatsApp» nach dieser Markierung. Wer eingetragen ist und weder zum Depot gehört noch pausiert, MUST als «Auszutragen» gelten. Der Status MUST immer den aktuellen Betriebsdaten entsprechen.

#### Scenario: Neues Mitglied
- **WHEN** eine Person neu zum Depot gehört
- **THEN** hat sie den Status «Einzutragen»

#### Scenario: Austritt
- **GIVEN** eine eingetragene Person
- **WHEN** ihre Abo-Mitgliedschaft endet und keine weitere im Depot folgt
- **THEN** hat sie den Status «Auszutragen»

#### Scenario: Rückkehr vor dem Austragen
- **GIVEN** eine Person mit Status «Auszutragen»
- **WHEN** sie wieder zum Depot gehört
- **THEN** hat sie den Status «Eingetragen»

#### Scenario: Rückkehr nach dem Austragen
- **GIVEN** eine Person, deren Austragen bestätigt wurde
- **WHEN** sie wieder zum Depot gehört
- **THEN** hat sie den Status «Einzutragen»

#### Scenario: Kein WhatsApp und ausgetreten
- **GIVEN** eine als «Kein WhatsApp» markierte Person
- **WHEN** sie das Depot verlässt und später wiederkommt
- **THEN** fehlt sie in der Zwischenzeit auf der Seite
- **AND** danach hat sie wieder den Status «Kein WhatsApp»

### Requirement: WhatsApp-Nummer
Als WhatsApp-Nummer SHALL die Mobilnummer gelten, ohne brauchbare Mobilnummer die Telefonnummer. Beim Vergleich MUST NOT Leerzeichen, Trennzeichen oder die Schreibweise der Schweizer Vorwahl (+41, 0041, 0) einen Unterschied machen.

#### Scenario: Andere Schreibweise
- **GIVEN** eine mit «079 123 45 67» eingetragene Person
- **WHEN** ihre Mobilnummer auf «+41 (0)79 123 45 67» geändert wird
- **THEN** bleibt sie «Eingetragen»

#### Scenario: Neue Nummer
- **GIVEN** eine mit «079 123 45 67» eingetragene Person
- **WHEN** ihre Mobilnummer auf «078 765 43 21» geändert wird
- **THEN** hat sie den Status «Nummer geändert» mit bisheriger und neuer Nummer

#### Scenario: Nummer wieder wie im Chat
- **GIVEN** eine Person mit Status «Nummer geändert»
- **WHEN** ihre Mobilnummer wieder der eingetragenen entspricht
- **THEN** ist sie «Eingetragen»

#### Scenario: Ohne Mobilnummer
- **GIVEN** eine Person ohne Mobilnummer
- **WHEN** ihr Eintragen bestätigt wird
- **THEN** gilt ihre Telefonnummer als eingetragen

### Requirement: Übersicht
Die Seite SHALL die Anzahl Personen des Depots nennen und je Person Vorname, Nachname, E-Mail-Adresse, Telefon, Mobiltelefon und Status zeigen, pausierende eingeschlossen, aber nicht mitgezählt. Auszutragende MUST in einer eigenen Tabelle mit Name, eingetragener Nummer und E-Mail-Adresse stehen. Diese MUST fehlen, wenn niemand auszutragen ist. Das Öffnen der Seite MUST NOT Daten ändern.

#### Scenario: Offene Austritte
- **GIVEN** eine Person ist auszutragen
- **WHEN** die Seite geöffnet wird
- **THEN** steht sie nur in der Tabelle der offenen Austritte, mit der Nummer, die im Chat eingetragen ist

#### Scenario: Leeres Depot
- **WHEN** niemand zum Depot gehört, pausiert oder auszutragen ist
- **THEN** sagt die Seite, dass das Depot keine Mitglieder hat

### Requirement: Bestätigen
Die Seite SHALL je Status nur diese Bestätigungen anbieten: bei «Einzutragen» «Im Chat eingetragen» und «Kein WhatsApp», bei «Nummer geändert» «Nummer im Chat geändert», bei «Kein WhatsApp» «Zurücksetzen», bei «Auszutragen» «Aus Chat ausgetragen». Eine Bestätigung MUST den neuen Status festhalten und zur Seite zurückführen. «Im Chat eingetragen» und «Nummer im Chat geändert» MUST die angezeigte Nummer als eingetragen vermerken.

#### Scenario: Eintragen
- **GIVEN** eine einzutragende Person mit der Mobilnummer «079 123 45 67»
- **WHEN** «Im Chat eingetragen» gewählt wird
- **THEN** ist sie «Eingetragen», und «079 123 45 67» gilt als eingetragene Nummer

#### Scenario: Kein WhatsApp und zurück
- **WHEN** eine einzutragende Person als «Kein WhatsApp» markiert und danach zurückgesetzt wird
- **THEN** ist sie zuerst «Kein WhatsApp» und dann wieder «Einzutragen»

#### Scenario: Austragen
- **WHEN** bei einer auszutragenden Person «Aus Chat ausgetragen» gewählt wird
- **THEN** erscheint sie nicht mehr auf der Seite

### Requirement: Überholte Bestätigung
Eine Bestätigung, die nicht zum aktuellen Status passt oder eine andere als die aktuelle Nummer betrifft, MUST ohne Änderung abgewiesen werden. Die Seite SHALL danach den aktuellen Stand und einen Hinweis zeigen.

#### Scenario: Bereits bestätigt
- **GIVEN** zwei Personen haben die Seite offen, und die erste hat das Eintragen einer Person bestätigt
- **WHEN** die zweite dieselbe Person als «Kein WhatsApp» markiert
- **THEN** bleibt die Person «Eingetragen», und ein Hinweis erscheint

#### Scenario: Nummer inzwischen geändert
- **GIVEN** die Seite zeigt eine einzutragende Person mit «079 123 45 67»
- **WHEN** ihre Nummer auf «078 765 43 21» ändert und danach auf der alten Seite «Im Chat eingetragen» gewählt wird
- **THEN** bleibt sie «Einzutragen» mit der neuen Nummer, und ein Hinweis erscheint

### Requirement: Gelöschte Mitglieder
Wird eine eingetragene Person in der Datenverwaltung gelöscht, SHALL sie mit den bei der letzten Bestätigung bekannten Angaben (Name, E-Mail-Adresse, eingetragene Nummer) auszutragen bleiben. Nach dem Bestätigen des Austragens MUST NOT etwas über sie im Chatstatus gespeichert bleiben. Die Markierung «Kein WhatsApp» einer gelöschten Person MUST spätestens beim nächsten täglichen Lauf entfernt werden.

#### Scenario: Eingetragene Person gelöscht
- **GIVEN** eine eingetragene Person
- **WHEN** ihr Mitgliederkonto gelöscht wird
- **THEN** steht sie mit Name, E-Mail-Adresse und eingetragener Nummer bei den offenen Austritten
- **AND** nach «Aus Chat ausgetragen» ist kein Chat-Eintrag mehr gespeichert

### Requirement: Fehlendes Depot
Gibt es in der Datenverwaltung kein Depot mit dem hinterlegten Namen, SHALL die Seite darauf hinweisen und MUST NOT Personen oder Bestätigungen anzeigen. Die tägliche Meldung MUST in diesem Fall als fehlgeschlagen gelten.

#### Scenario: Depot umbenannt
- **GIVEN** 20 eingetragene Personen
- **WHEN** das Depot umbenannt und die Seite geöffnet wird
- **THEN** nennt ein Hinweis den gesuchten Namen, und niemand erscheint als auszutragen
- **AND** nach dem Zurückbenennen sind alle wieder «Eingetragen»

### Requirement: Tägliche Meldung
Das System SHALL täglich eine Mail mit allen offenen Mutationen versenden, getrennt nach «Einzutragen», «Nummer geändert» und «Auszutragen», je Person mit Name, Nummer (bei geänderter Nummer die bisherige und die neue) und E-Mail-Adresse, dazu ein Link auf die Seite. Leere Abschnitte MUST fehlen. Ohne offene Mutation MUST NOT eine Mail versendet werden. Eine Mutation wird täglich gemeldet, bis sie bestätigt ist oder sich erledigt hat.

#### Scenario: Offene Mutationen
- **GIVEN** eine Person ist einzutragen und eine auszutragen
- **WHEN** die tägliche Meldung läuft
- **THEN** nennt die Mail beide in ihrem Abschnitt, ohne den Abschnitt «Nummer geändert»

#### Scenario: Nichts offen
- **GIVEN** alle Personen sind eingetragen oder als «Kein WhatsApp» markiert
- **WHEN** die tägliche Meldung läuft
- **THEN** wird keine Mail versendet

#### Scenario: Ohne Besuch der Seite
- **GIVEN** seit gestern gehört eine neue Person zum Depot, und niemand hat die Seite geöffnet
- **WHEN** die tägliche Meldung läuft
- **THEN** ist die neue Person als einzutragen gemeldet

### Requirement: Empfänger der Meldung
Die Meldung SHALL an jedes aktive Mitglied gehen, dem «Tellidepot verwalten» am Benutzer oder über eine Gruppe zugewiesen ist, je Person eine eigene Mail. Superuser ohne diese Zuweisung sowie deaktivierte Mitglieder und Benutzerkonten MUST NOT eine Mail erhalten.

#### Scenario: Zuweisung am Benutzer und über eine Gruppe
- **GIVEN** Anna hat die Berechtigung am Benutzer, Beat über eine Gruppe, Carla auf beiden Wegen
- **WHEN** offene Mutationen gemeldet werden
- **THEN** erhalten alle drei genau eine Mail

#### Scenario: Superuser
- **GIVEN** ein Superuser ohne und einer mit zugewiesener Berechtigung
- **WHEN** offene Mutationen gemeldet werden
- **THEN** erhält nur der zweite eine Mail

#### Scenario: Deaktiviertes Mitglied
- **GIVEN** ein deaktiviertes Mitglied mit zugewiesener Berechtigung
- **WHEN** offene Mutationen gemeldet werden
- **THEN** erhält es keine Mail

#### Scenario: Niemand zugewiesen
- **WHEN** offene Mutationen bestehen und niemandem die Berechtigung zugewiesen ist
- **THEN** wird keine Mail versendet, und das Protokoll des Laufs hält fest, dass Empfänger fehlen

### Requirement: Ablauf der Meldung
Die tägliche Meldung SHALL im Ablauf des Protokolls jede offene Mutation mit Status und Id des Mitglieds festhalten, dazu die Ids der Mitglieder, an die sie ging. Bei einem gelöschten Mitglied MUST die Id des Chat-Eintrags dastehen.

#### Scenario: Gemeldete Mutationen
- **GIVEN** eine Person ist einzutragen und eine auszutragen, und Anna hat die Berechtigung
- **WHEN** die tägliche Meldung läuft
- **THEN** nennt der Ablauf die Ids beider Personen mit ihrem Status und die Id von Anna als Empfängerin

#### Scenario: Gelöschtes Mitglied
- **GIVEN** eine eingetragene Person wurde in der Datenverwaltung gelöscht
- **WHEN** die tägliche Meldung läuft
- **THEN** nennt der Ablauf die Id ihres Chat-Eintrags, ohne Namen

#### Scenario: Niemand zugewiesen
- **WHEN** offene Mutationen bestehen und niemandem die Berechtigung zugewiesen ist
- **THEN** nennt der Ablauf die Mutationen und dass Empfänger fehlen
