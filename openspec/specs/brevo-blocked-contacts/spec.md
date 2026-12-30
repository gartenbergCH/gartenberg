# brevo-blocked-contacts Specification

## Purpose

Die zuständigen Personen erkennen, welche Kontakte bei Brevo blockiert sind und deshalb keine Rundmails mehr erhalten, und können sie auf anderem Weg erreichen.

## Requirements

### Requirement: Menüeintrag und Zugriff
Das Adminmenü SHALL den Eintrag «Kontaktsync» genau dann anzeigen, wenn die Person die Berechtigung «Kontaktsync ansehen und Meldungen erhalten» hat. Die Seite MUST dieselbe Berechtigung verlangen.

#### Scenario: Berechtigte Person
- **WHEN** eine Person mit der Berechtigung den Eintrag «Kontaktsync» öffnet
- **THEN** sieht sie die blockierten Kontakte

#### Scenario: Superuser
- **WHEN** ein Superuser ohne zugewiesene Berechtigung das Adminmenü sieht
- **THEN** enthält es «Kontaktsync», und die Seite lässt sich öffnen

#### Scenario: Ohne Berechtigung
- **WHEN** ein Mitglied ohne die Berechtigung die Adresse der Seite aufruft
- **THEN** wird der Zugriff verweigert, und sein Menü enthält den Eintrag nicht

### Requirement: Übersicht der blockierten Kontakte
Die Seite SHALL alle blockierten Kontakte des Kontos GartenBerg, die auf mindestens einer Liste stehen, mit Vorname, Nachname, E-Mail-Adresse, den Namen ihrer Listen und einem Link auf den Kontakt bei Brevo zeigen, dazu ihre Anzahl. Sie MUST den aktuellen Stand bei Brevo wiedergeben und MUST NOT etwas ändern.

#### Scenario: Auf zwei Listen
- **GIVEN** ein blockierter Kontakt steht auf zwei Listen
- **WHEN** die Seite geöffnet wird
- **THEN** erscheint er einmal, mit den Namen beider Listen

#### Scenario: Niemand blockiert
- **WHEN** kein Kontakt auf einer Liste blockiert ist
- **THEN** sagt die Seite, dass es keine blockierten Kontakte gibt

### Requirement: Übersicht nicht verfügbar
Lassen sich die Kontakte nicht laden oder ist das Konto GartenBerg nicht eingerichtet, SHALL die Seite einen entsprechenden Hinweis zeigen. Sie MUST NOT den Eindruck erwecken, es sei niemand blockiert, und MUST NOT technische Einzelheiten nennen.

#### Scenario: Brevo antwortet nicht
- **WHEN** die Seite geöffnet wird, während Brevo nicht erreichbar ist
- **THEN** erscheint ein Hinweis auf den Ladefehler, ohne Tabelle und ohne Anzahl

#### Scenario: Nicht eingerichtet
- **WHEN** die Seite ohne Schlüssel oder ohne Einstellungen geöffnet wird
- **THEN** sagt sie, dass das Konto nicht eingerichtet ist

### Requirement: Tägliche Meldung
Das System SHALL täglich eine Mail mit den meldepflichtigen blockierten Kontakten des Kontos GartenBerg versenden, je Kontakt mit Name, E-Mail-Adresse, Namen der Listen und Link auf den Kontakt bei Brevo. Ein Kontakt MUST täglich gemeldet werden, solange er blockiert und meldepflichtig ist. Ohne meldepflichtigen Kontakt MUST NOT eine Mail versendet werden.

#### Scenario: Blockierter Hauptbezüger
- **GIVEN** ein Hauptbezüger ist seit gestern blockiert
- **WHEN** die Meldung heute und morgen läuft
- **THEN** nennen ihn beide Mails

#### Scenario: Ohne E-Mail-Adresse
- **GIVEN** ein blockierter Kontakt ohne E-Mail-Adresse
- **WHEN** die Meldung läuft
- **THEN** nennt ihn die Mail mit einem Link, der auf seinen Kontakt führt

#### Scenario: Nichts zu melden
- **WHEN** kein meldepflichtiger Kontakt blockiert ist
- **THEN** wird keine Mail versendet, und der Lauf ist erfolgreich

### Requirement: Meldung nur für ein aktives Konto
Solange das Konto GartenBerg inaktiv ist, MUST NOT eine Meldung versendet werden. Der Lauf SHALL erfolgreich sein und das Konto als inaktiv nennen.

#### Scenario: Vor der Umstellung
- **GIVEN** das Konto GartenBerg ist erfasst, aber inaktiv, und ein Hauptbezüger ist blockiert
- **WHEN** die Meldung läuft
- **THEN** wird keine Mail versendet
- **AND** die Seite «Kontaktsync» zeigt den blockierten Kontakt

### Requirement: Ausnahmelisten
Nicht meldepflichtig SHALL sein, wer ausschliesslich auf den Listen Nebenbezüger, Interessierte und «Interessierte (manuell)» steht. Wer auf einer weiteren oder auf gar keiner Liste steht, MUST gemeldet werden. Massgebend sind die hinterlegten Nummern, nicht die Namen bei Brevo.

#### Scenario: Nur Nebenbezüger
- **GIVEN** ein blockierter Kontakt steht nur auf der Liste Nebenbezüger
- **WHEN** die Meldung läuft
- **THEN** fehlt er in der Mail, steht aber auf der Seite

#### Scenario: Zusätzlich Hauptbezüger
- **GIVEN** ein blockierter Kontakt steht auf den Listen Interessierte und Hauptbezüger
- **WHEN** die Meldung läuft
- **THEN** nennt ihn die Mail

#### Scenario: Ohne Liste
- **GIVEN** ein blockierter, geschützter Kontakt steht auf keiner Liste
- **WHEN** die Meldung läuft
- **THEN** nennt ihn die Mail

### Requirement: Meldung nicht möglich
Ist Brevo nicht erreichbar oder gibt es eine hinterlegte Ausnahmeliste dort nicht, SHALL die Meldung fehlschlagen und MUST NOT eine Liste blockierter Kontakte versenden. Bei unvollständiger Einrichtung und in Testumgebungen MUST sie sich wie der Abgleich verhalten. Ein fehlgeschlagener Abgleich MUST NOT die Meldung verhindern.

#### Scenario: Ausnahmeliste fehlt
- **GIVEN** die hinterlegte Interessiertenliste wurde bei Brevo gelöscht
- **WHEN** die Meldung läuft
- **THEN** schlägt der Lauf fehl und nennt die gesuchte Nummer

#### Scenario: Abgleich fehlgeschlagen
- **GIVEN** der Abgleich ist heute fehlgeschlagen
- **WHEN** Brevo für die Meldung erreichbar ist
- **THEN** wird sie trotzdem versendet

### Requirement: Empfänger und Protokoll der Meldung
Die Meldung SHALL an dieselben Personen gehen wie der Änderungsbericht des Abgleichs, je Person eine eigene Mail. Das Ergebnis im Protokoll MUST die Anzahl gemeldeter Kontakte nennen, der Ablauf jeden mit der Id des Mitglieds, falls es eines gibt, und der Id bei Brevo. Namen und E-Mail-Adressen MUST in beiden fehlen.

#### Scenario: Zwei Zugewiesene
- **GIVEN** zwei aktive Mitglieder mit zugewiesener Berechtigung
- **WHEN** drei Kontakte zu melden sind
- **THEN** erhalten beide eine Mail, und das Ergebnis nennt drei Kontakte und zwei Empfänger
- **AND** der Ablauf nennt die drei Kontakte mit ihren Ids

#### Scenario: Niemand zugewiesen
- **WHEN** Kontakte zu melden sind und niemand die Berechtigung hat
- **THEN** wird keine Mail versendet, und das Protokoll hält fest, dass Empfänger fehlen
