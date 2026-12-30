# brevo-contact-sync Specification

## Purpose

Die Verteilerlisten bei Brevo entsprechen den tatsächlichen Mitgliederverhältnissen, damit Rundmails die richtigen Personen erreichen und niemand Mails erhält, der sie nicht mehr erhalten soll.

## Requirements

### Requirement: Täglicher Abgleich
Das System SHALL die Verteilerlisten jedes aktiven Brevo-Kontos einmal täglich mit den aktuellen Betriebsdaten abgleichen. Schlägt der Abgleich eines Kontos fehl, MUST das andere trotzdem abgeglichen werden, und der Lauf MUST danach als fehlgeschlagen gelten.

#### Scenario: Beide Konten
- **GIVEN** die Konten GartenBerg und Irene sind eingerichtet und aktiv
- **WHEN** die tägliche Aufgabe läuft
- **THEN** entsprechen die Listen beider Konten den Betriebsdaten

#### Scenario: Ein Konto schlägt fehl
- **GIVEN** Brevo weist den Schlüssel des Kontos GartenBerg ab
- **WHEN** die tägliche Aufgabe läuft
- **THEN** ist das Konto Irene abgeglichen
- **AND** der Lauf gilt als fehlgeschlagen, mit dem Konto GartenBerg im Fehlergrund

#### Scenario: Zweiter Lauf ohne Änderungen
- **GIVEN** ein erfolgreicher Lauf, seither unveränderte Betriebsdaten und Kontakte
- **WHEN** die Aufgabe erneut läuft
- **THEN** wird bei Brevo nichts geändert

### Requirement: Einstellungen in der Datenverwaltung
Die Datenverwaltung SHALL je Brevo-Konto die Nummern der Listen Hauptbezüger, Nebenbezüger und Genossenschafter ohne Abo verlangen und die Nummern der Listen «Interessierte» und «Interessierte (manuell)» sowie das Löschen aller Kontakte ohne Liste als freiwillige Angaben anbieten. Dieselbe Nummer MUST NOT zweimal im gleichen Konto stehen. Änderungen MUST beim nächsten Lauf gelten.

#### Scenario: Konto erfassen
- **WHEN** eine Person mit der entsprechenden Berechtigung das Konto Irene mit drei Listennummern erfasst
- **THEN** wird es gespeichert, ohne Interessiertenliste

#### Scenario: Nummer doppelt
- **WHEN** Hauptbezüger und Nebenbezüger dieselbe Nummer erhalten
- **THEN** wird die Eingabe mit einem Hinweis abgewiesen

### Requirement: Konto aktivieren
Ein neu erfasstes Konto SHALL inaktiv sein, bis es in der Datenverwaltung aktiviert wird. Ein inaktives Konto MUST NOT abgeglichen werden, weder täglich noch von Hand, und der Lauf MUST es als inaktiv nennen, ohne fehlzuschlagen. Vorschau und Seite «Kontaktsync» MUST auch mit einem inaktiven Konto funktionieren.

#### Scenario: Vor der Umstellung
- **GIVEN** ein erfasstes, inaktives Konto mit Schlüssel und einem abweichenden Kontakt
- **WHEN** die tägliche Aufgabe läuft
- **THEN** ist der Kontakt unverändert, und das Ergebnis nennt das Konto als inaktiv

### Requirement: Schlüssel aus der Umgebung
Die API-Schlüssel SHALL ausschliesslich aus Umgebungsvariablen stammen. Sie MUST NOT in Datenverwaltung, Protokoll, Log, Fehlermeldungen oder Mails erscheinen.

#### Scenario: Abgewiesener Schlüssel
- **WHEN** Brevo einen Schlüssel abweist
- **THEN** nennen Protokoll und Fehlermail Konto und Grund, aber nicht den Schlüssel

### Requirement: Unvollständige Einrichtung
Fehlen für ein Konto sowohl Schlüssel als auch Einstellungen, SHALL es als nicht eingerichtet übersprungen werden, ohne Fehler. Fehlt bei einem aktiven Konto der Schlüssel oder zu einem Schlüssel das Konto, MUST der Lauf fehlschlagen und das Fehlende nennen.

#### Scenario: Nichts eingerichtet
- **WHEN** die Aufgabe ohne Schlüssel und ohne Einstellungen läuft
- **THEN** ist der Lauf erfolgreich mit dem Ergebnis, dass kein Konto eingerichtet ist

#### Scenario: Schlüssel verschwunden
- **GIVEN** ein aktives Konto GartenBerg
- **WHEN** die Aufgabe läuft und seine Umgebungsvariable fehlt
- **THEN** schlägt der Lauf fehl und nennt die fehlende Umgebungsvariable

### Requirement: Testumgebungen
Auf Staging und im Debug-Modus MUST NOT das echte Brevo angesprochen werden, auch wenn Schlüssel und Einstellungen vorhanden sind. Ausgenommen ist eine ausdrücklich gesetzte Brevo-Adresse. Die Aufgaben SHALL dort ohne Fehler enden.

#### Scenario: Staging mit kopierten Daten
- **GIVEN** eine Staging-Instanz mit den Einstellungen der Produktion und einem Schlüssel
- **WHEN** die Aufgabe läuft
- **THEN** geht keine Anfrage an Brevo, und der Lauf ist erfolgreich mit einem entsprechenden Ergebnis

### Requirement: Hauptbezüger
Auf die Liste Hauptbezüger SHALL gehören, wer Hauptbezüger eines Abos ist, das nicht deaktiviert ist oder dessen Deaktivierung heute oder später liegt. Auch noch nicht aktivierte Abos zählen dazu.

#### Scenario: Neues Abo vor dem Start
- **GIVEN** ein bestelltes Abo ohne Aktivierungsdatum
- **WHEN** der Abgleich läuft
- **THEN** steht sein Hauptbezüger auf der Liste Hauptbezüger

#### Scenario: Letzter Tag
- **GIVEN** ein Abo mit dem heutigen Tag als Deaktivierungsdatum
- **WHEN** der Abgleich heute und morgen läuft
- **THEN** gehört der Hauptbezüger heute noch auf die Liste und morgen nicht mehr

### Requirement: Nebenbezüger
Auf die Liste Nebenbezüger SHALL gehören, wer heute eine laufende Abo-Mitgliedschaft in einem laufenden Abo hat und nicht auf die Liste Hauptbezüger gehört. Erster und letzter Tag zählen dazu.

#### Scenario: Mitbezüger
- **GIVEN** ein laufendes Abo mit einem Hauptbezüger und einer weiteren Person
- **WHEN** der Abgleich läuft
- **THEN** steht nur die weitere Person auf der Liste Nebenbezüger

### Requirement: Genossenschafter ohne Abo
Auf die Liste Genossenschafter ohne Abo SHALL gehören, wer einen bezahlten Anteilschein hat, der nicht oder erst heute oder später zurückbezahlt ist, und weder auf die Liste Hauptbezüger noch auf die Liste Nebenbezüger gehört.

#### Scenario: Mehrere Anteilscheine
- **GIVEN** eine Person ohne Abo mit zwei bezahlten Anteilscheinen
- **WHEN** der Abgleich läuft
- **THEN** steht sie genau einmal auf der Liste

#### Scenario: Unbezahlter Anteilschein
- **GIVEN** eine Person ohne Abo, deren einziger Anteilschein nicht bezahlt ist
- **WHEN** der Abgleich läuft
- **THEN** gehört sie nicht auf die Liste

### Requirement: Interessierte
Ist für ein Konto eine Interessiertenliste hinterlegt, SHALL auf sie gehören, wer Mitglied eines inzwischen deaktivierten Abos war und auf keine der drei übrigen Listen gehört. Die Liste «Interessierte (manuell)» MUST NOT verändert werden.

#### Scenario: Abo ausgelaufen
- **GIVEN** eine Person ohne Anteilschein, deren Abo gestern deaktiviert wurde
- **WHEN** der Abgleich läuft
- **THEN** wechselt sie von der bisherigen Liste zu den Interessierten

#### Scenario: Wieder ein Abo
- **GIVEN** eine Person auf der Interessiertenliste
- **WHEN** sie wieder ein laufendes Abo bezieht
- **THEN** steht sie auf der passenden Bezügerliste und nicht mehr bei den Interessierten

#### Scenario: Konto ohne Interessiertenliste
- **GIVEN** für das Konto Irene ist keine Interessiertenliste hinterlegt
- **WHEN** der Abgleich läuft
- **THEN** kommen ausgelaufene Mitglieder in diesem Konto auf keine Liste

### Requirement: Zuordnung über die E-Mail-Adresse
Kontakte SHALL ausschliesslich über die E-Mail-Adresse zugeordnet werden, ohne Rücksicht auf Gross- und Kleinschreibung. Kontakte bei Brevo ohne E-Mail-Adresse oder mit der Ersatzadresse eines SMS-Kontakts MUST unverändert bleiben.

#### Scenario: Andere Schreibweise
- **GIVEN** ein Mitglied mit «anna@example.org» und ein Kontakt mit «Anna@Example.org»
- **WHEN** der Abgleich läuft
- **THEN** gelten beide als dieselbe Person

#### Scenario: SMS-Kontakt
- **GIVEN** ein Kontakt ohne Liste, der nur eine Telefonnummer hat
- **WHEN** der Abgleich läuft
- **THEN** bleibt er bestehen

### Requirement: Kontakte nachführen
Das System SHALL fehlende Personen anlegen und aufnehmen, bestehende Kontakte aufnehmen, nicht mehr Zugehörige aus der Liste entfernen und abweichende Vor- und Nachnamen auf den Stand der Betriebsdaten bringen. Listen, die nicht hinterlegt sind, MUST unverändert bleiben.

#### Scenario: Neue Person
- **WHEN** ein neuer Hauptbezüger bei Brevo noch nicht vorhanden ist
- **THEN** wird er mit Vor- und Nachname angelegt und steht auf der Liste Hauptbezüger

#### Scenario: Name geändert
- **GIVEN** ein Kontakt mit dem früheren Nachnamen eines Mitglieds
- **WHEN** der Abgleich läuft
- **THEN** trägt er den aktuellen Nachnamen

#### Scenario: Fremde Liste
- **GIVEN** ein ausgetretenes Mitglied steht zusätzlich auf einer nicht hinterlegten Liste
- **WHEN** der Abgleich läuft
- **THEN** wird es nur aus der hinterlegten Liste entfernt und bleibt auf der anderen

### Requirement: Kontakt und Blockierung bleiben erhalten
Wechselt eine Person zwischen den hinterlegten Listen, MUST ihr Kontakt bestehen bleiben. Der Abgleich MUST NOT eine Blockierung aufheben.

#### Scenario: Abgemeldete Person wechselt die Liste
- **GIVEN** ein blockierter Hauptbezüger mit Anteilschein, dessen Abo gestern endete
- **WHEN** der Abgleich läuft
- **THEN** steht derselbe Kontakt auf der Liste Genossenschafter ohne Abo und ist weiterhin blockiert

### Requirement: Löschen
Einen Kontakt, der durch den Abgleich seine letzte Liste verliert, SHALL das System löschen. Ist für das Konto das Löschen aller Kontakte ohne Liste eingeschaltet, MUST es auch Kontakte löschen, die schon vorher auf keiner Liste standen; sonst MUST es diese unverändert lassen.

#### Scenario: Letzte Liste
- **GIVEN** ein Kontakt steht nur auf der Liste Nebenbezüger
- **WHEN** die Person auf keine Liste mehr gehört
- **THEN** wird der Kontakt gelöscht

#### Scenario: Verwaister Kontakt
- **GIVEN** in beiden Konten ein Kontakt ohne Liste, und nur bei GartenBerg ist das Löschen aller Kontakte ohne Liste eingeschaltet
- **WHEN** der Abgleich läuft
- **THEN** wird der Kontakt nur bei GartenBerg gelöscht

### Requirement: Geschützte Adressen
In der Datenverwaltung SHALL sich E-Mail-Adressen als geschützt erfassen lassen. Kontakte mit einer geschützten Adresse MUST NOT gelöscht werden, in keinem Konto. Aus einer Liste, in die sie nicht mehr gehören, MUST sie entfernt werden. Ungültige und bereits erfasste Adressen MUST abgewiesen werden.

#### Scenario: Testempfänger ohne Liste
- **GIVEN** «Tessa@example.org» ist geschützt, und der Kontakt «tessa@example.org» steht auf keiner Liste
- **WHEN** der Abgleich läuft
- **THEN** bleibt der Kontakt bestehen
- **AND** das Protokoll nennt die Anzahl geschützter Kontakte

#### Scenario: Geschützt und nicht mehr zugehörig
- **GIVEN** ein geschützter Kontakt steht nur auf der Liste Hauptbezüger, ohne dorthin zu gehören
- **WHEN** der Abgleich läuft
- **THEN** wird er aus der Liste entfernt, aber nicht gelöscht

### Requirement: Prüfung vor der ersten Änderung
Bevor das System in einem Konto etwas ändert, SHALL es alle Listen und Kontakte vollständig gelesen haben. Fehlt eine hinterlegte Liste, sind die Kontakte nicht vollständig lesbar oder ergeben die Betriebsdaten keinen einzigen Hauptbezüger, MUST das Konto unverändert bleiben und der Lauf fehlschlagen.

#### Scenario: Liste fehlt
- **GIVEN** die hinterlegte Liste Nebenbezüger gibt es bei Brevo nicht
- **WHEN** der Abgleich läuft
- **THEN** wird in diesem Konto nichts geändert
- **AND** der Fehlergrund nennt die gesuchte Nummer und die vorhandenen Listen

#### Scenario: Keine Hauptbezüger
- **GIVEN** in den Betriebsdaten gibt es kein laufendes oder bestelltes Abo
- **WHEN** der Abgleich läuft
- **THEN** wird kein Kontakt entfernt oder gelöscht, und der Lauf schlägt fehl

### Requirement: Fehler bei einzelnen Kontakten
Weist Brevo die Änderung eines einzelnen Kontakts ab, SHALL das System die übrigen weiter verarbeiten und den Lauf danach als fehlgeschlagen melden. Ist Brevo nicht erreichbar oder weist es den Schlüssel ab, MUST das System das Konto abbrechen. Bereits ausgeführte Änderungen bleiben bestehen, und der nächste Lauf MUST den Rest nachholen.

#### Scenario: Eine Adresse wird abgewiesen
- **GIVEN** drei neue Personen, und Brevo weist die Adresse der zweiten ab
- **WHEN** der Abgleich läuft
- **THEN** sind die erste und die dritte aufgenommen
- **AND** der Lauf gilt als fehlgeschlagen mit einem nicht verarbeiteten Kontakt

#### Scenario: Unterbruch
- **GIVEN** Brevo ist nach der Hälfte der Änderungen nicht mehr erreichbar
- **WHEN** der nächste Lauf ungestört ist
- **THEN** entsprechen die Listen den Betriebsdaten

### Requirement: Änderungsbericht
Wurde etwas geändert, SHALL das System genau einen Bericht je Lauf versenden, mit jeder ausgeführten Änderung je Konto: Name, E-Mail-Adresse und was geändert wurde. Nicht ausgeführte Änderungen MUST darin fehlen. Ohne Änderung MUST NOT ein Bericht versendet werden.

#### Scenario: Änderungen in beiden Konten
- **WHEN** ein Lauf in beiden Konten eine Person aufnimmt und bei GartenBerg einen Kontakt löscht
- **THEN** erhält jede empfangende Person eine Mail mit allen drei Änderungen, nach Konto getrennt

#### Scenario: Nichts zu tun
- **WHEN** alle Listen den Betriebsdaten entsprechen
- **THEN** wird keine Mail versendet

#### Scenario: Teilweise fehlgeschlagen
- **GIVEN** eine von drei Änderungen schlägt fehl
- **WHEN** der Lauf endet
- **THEN** nennt der Bericht die zwei ausgeführten

### Requirement: Empfänger
Der Bericht SHALL an jedes aktive Mitglied gehen, dem «Kontaktsync ansehen und Meldungen erhalten» am Benutzer oder über eine Gruppe zugewiesen ist, je Person eine eigene Mail. Superuser ohne Zuweisung sowie deaktivierte Mitglieder und Benutzerkonten MUST NOT eine Mail erhalten. Ist niemandem die Berechtigung zugewiesen, MUST der Abgleich trotzdem laufen und das Protokoll es festhalten.

#### Scenario: Benutzer und Gruppe
- **GIVEN** Anna hat die Berechtigung am Benutzer, Beat über eine Gruppe, ein Superuser hat keine Zuweisung
- **WHEN** ein Lauf etwas geändert hat
- **THEN** erhalten Anna und Beat je eine Mail, der Superuser keine

#### Scenario: Niemand zugewiesen
- **WHEN** ein Lauf etwas ändert und niemand die Berechtigung hat
- **THEN** sind die Änderungen ausgeführt, und das Protokoll hält fest, dass Empfänger fehlen

### Requirement: Ergebnis ohne Personendaten
Ergebnis und Fehlergrund eines Laufs SHALL je Konto die Anzahl neuer, geänderter, entfernter, gelöschter und geschützter Kontakte nennen. Sie MUST NOT Namen oder E-Mail-Adressen enthalten.

#### Scenario: Abgewiesene Adresse
- **WHEN** Brevo eine Adresse mit einer Meldung abweist, die diese Adresse enthält
- **THEN** steht die Adresse weder im Ergebnis noch in der Fehlermail

### Requirement: Ablauf des Abgleichs
Der Ablauf im Protokoll SHALL je Konto jede ausgeführte und jede fehlgeschlagene Änderung mit der Id des Mitglieds, der Id des Kontakts bei Brevo und der Art der Änderung nennen, dazu die als geschützt behaltenen Kontakte und die Anzahl Empfänger des Berichts. Gehört ein Kontakt zu keinem Mitglied, genügt seine Id bei Brevo. Namen und E-Mail-Adressen MUST fehlen.

#### Scenario: Gelöschter Kontakt eines Mitglieds
- **WHEN** ein Lauf den Kontakt eines Mitglieds löscht
- **THEN** nennt der Ablauf die Id des Mitglieds, die Id bei Brevo und das Löschen

#### Scenario: Gelöschter Kontakt ohne Mitglied
- **WHEN** ein Lauf einen Kontakt löscht, dessen E-Mail-Adresse zu keinem Mitglied gehört
- **THEN** nennt der Ablauf nur seine Id bei Brevo
- **AND** Name und E-Mail-Adresse stehen im Änderungsbericht

#### Scenario: Abbruch unterwegs
- **GIVEN** Brevo ist nach zwei ausgeführten Änderungen nicht mehr erreichbar
- **WHEN** der Lauf fehlschlägt
- **THEN** stehen diese zwei Änderungen im Ablauf

### Requirement: Vorschau
Die Vorschau des Abgleichs SHALL je erfasstem Konto alle Änderungen auflisten, die ein Lauf mit denselben Daten ausführen würde, mit denselben Ids wie der Ablauf des Abgleichs. Das Ergebnis MUST ihre Anzahl nennen, auch wenn sie null ist. Die Vorschau MUST NOT bei Brevo etwas ändern oder einen Bericht versenden.

#### Scenario: Gleicher Stand wie bisher
- **GIVEN** das Dashboard hat die Listen soeben mit denselben Betriebsdaten abgeglichen
- **WHEN** die Vorschau läuft
- **THEN** nennt das Ergebnis für jedes Konto null Änderungen

#### Scenario: Abweichung
- **GIVEN** ein Hauptbezüger fehlt auf seiner Liste
- **WHEN** zuerst die Vorschau und danach der Abgleich läuft
- **THEN** nennt die Vorschau genau die Änderung, die der Abgleich ausführt
- **AND** bis zum Abgleich ist bei Brevo nichts verändert
