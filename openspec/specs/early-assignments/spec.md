# early-assignments Specification

## Purpose

Arbeitseinsätze, die ein Mitglied vor Beginn seines Abos geleistet hat und die deshalb keinem Abo angerechnet werden, gehen nicht verloren: Die zuständigen Personen erfahren davon und sehen, welche bereits nachgetragen sind.

## Requirements

### Requirement: Verfrühter Arbeitseinsatz
Als verfrüht SHALL ein geleisteter Arbeitseinsatz gelten, an dessen Tag das Mitglied an keinem Abo beteiligt war, der aber vor einem späteren Beitritt liegt. Beitritts- und Austrittstag MUST als beteiligt zählen, wie bei der Anrechnung durch juntagrico; massgebend ist der Tag in Schweizer Zeit. Künftige und abgesagte Einsätze MUST NOT als verfrüht gelten. Eine Begrenzung auf bestimmte Jahre gibt es nicht.

#### Scenario: Vor dem ersten Abo
- **GIVEN** Anna leistete am 10.3. einen Einsatz und trat ihrem ersten Abo am 1.4. bei
- **WHEN** die Übersicht geöffnet wird
- **THEN** ist der Einsatz verfrüht

#### Scenario: Lücke zwischen zwei Abos
- **GIVEN** Beats erstes Abo endete am 31.12., sein nächstes beginnt am 1.4.
- **WHEN** er am 10.2. einen Einsatz geleistet hat
- **THEN** ist der Einsatz verfrüht

#### Scenario: Am ersten und am letzten Tag
- **WHEN** ein Einsatz auf den Beitrittstag oder den Austrittstag eines Mitglieds fällt
- **THEN** ist er nicht verfrüht

#### Scenario: Ohne späteres Abo
- **WHEN** ein Mitglied ohne Abo einen Einsatz leistet und kein Beitrittsdatum danach hat
- **THEN** ist der Einsatz nicht verfrüht

#### Scenario: Künftig oder abgesagt
- **GIVEN** ein Abo beginnt in drei Monaten
- **WHEN** das Mitglied für nächste Woche angemeldet ist oder sein Einsatz von letzter Woche abgesagt wurde
- **THEN** ist keiner der beiden verfrüht

#### Scenario: Kurz nach Mitternacht
- **GIVEN** ein Beitritt am 1.7.
- **WHEN** der Einsatz am 1.7. um 00:30 Schweizer Zeit begann
- **THEN** ist er nicht verfrüht

### Requirement: Abobeginn
Als Abobeginn eines verfrühten Einsatzes SHALL der früheste Beitritt des Mitglieds nach dem Einsatztag gelten.

#### Scenario: Zwei spätere Abos
- **GIVEN** nach dem Einsatz trat das Mitglied am 1.4.2025 und nach einem Unterbruch am 1.1.2026 einem Abo bei
- **WHEN** die Übersicht geöffnet wird
- **THEN** steht als Abobeginn der 1.4.2025

### Requirement: Menüpunkt und Zugriff
Das Adminmenü SHALL unter «Arbeitseinsätze» den Punkt «Verfrüht» anzeigen, der auf die Übersicht führt. Menüpunkt und Seite MUST dieselbe Berechtigung verlangen wie die bestehende Einsatzübersicht (Arbeitseinsätze ansehen oder ändern).

#### Scenario: Berechtigte Person
- **WHEN** eine Person mit der Berechtigung, Arbeitseinsätze anzusehen, die Seite über das Menü öffnet
- **THEN** sieht sie die Übersicht, und das Untermenü «Arbeitseinsätze» ist aufgeklappt

#### Scenario: Ohne Berechtigung
- **WHEN** ein Mitglied ohne diese Berechtigung die Adresse der Seite aufruft
- **THEN** wird der Zugriff verweigert

### Requirement: Übersicht
Die Seite SHALL je verfrühtem Einsatz eine Zeile zeigen mit Vor- und Nachname, E-Mail-Adresse, Datum und Bezeichnung des Einsatzes, Wert, Abobeginn, Status und einem Link auf den Einsatz in der Datenverwaltung. Bei nachgetragenen MUST zusätzlich stehen, wann und durch wen bestätigt wurde. Die Seite MUST erklären, was mit einem offenen Einsatz zu tun ist.

#### Scenario: Zwei Einsätze derselben Person
- **GIVEN** Anna hat zwei verfrühte Einsätze, einer ist nachgetragen
- **WHEN** die Übersicht geöffnet wird
- **THEN** stehen beide in einer eigenen Zeile mit eigenem Status

#### Scenario: Keine verfrühten Einsätze
- **WHEN** es keinen verfrühten Einsatz gibt
- **THEN** sagt die Seite das und zeigt keine Tabelle

### Requirement: Reihenfolge der Übersicht
Offene Einsätze SHALL vor nachgetragenen stehen, innerhalb beider Gruppen die jüngsten zuerst.

#### Scenario: Gemischter Stand
- **GIVEN** offene Einsätze vom 1.2. und 1.3. und ein nachgetragener vom 1.4.
- **WHEN** die Übersicht geöffnet wird
- **THEN** ist die Reihenfolge 1.3., 1.2., 1.4.

### Requirement: Nachtrag bestätigen
Ein offener Einsatz SHALL sich auf der Seite einzeln als nachgetragen bestätigen lassen. Das System MUST Zeitpunkt und Name der bestätigenden Person festhalten und danach die aktualisierte Übersicht zeigen. Der Status «Nachgetragen» MUST nur durch eine Bestätigung entstehen und lässt sich nicht zurücknehmen.

#### Scenario: Bestätigen
- **WHEN** Carla den Nachtrag eines offenen Einsatzes bestätigt
- **THEN** steht er als «Nachgetragen» mit Zeitpunkt und ihrem Namen in der Übersicht

#### Scenario: Weiterer Einsatz derselben Person
- **GIVEN** Annas verfrühter Einsatz ist nachgetragen
- **WHEN** ein weiterer verfrühter Einsatz von ihr dazukommt
- **THEN** ist dieser offen

### Requirement: Überholte Bestätigung
Ist der Einsatz bereits als nachgetragen vermerkt, SHALL der bestehende Vermerk unverändert bleiben. Gilt der Einsatz nicht mehr als verfrüht oder gibt es ihn nicht mehr, MUST NOT etwas vermerkt werden. In beiden Fällen MUST ein Hinweis den Grund nennen.

#### Scenario: Inzwischen von jemand anderem bestätigt
- **GIVEN** zwei Personen haben die Übersicht mit demselben offenen Einsatz geöffnet
- **WHEN** beide nacheinander oder gleichzeitig bestätigen
- **THEN** bleibt der erste Vermerk bestehen, und die zweite Person sieht einen Hinweis

#### Scenario: Abobeginn vorverlegt
- **GIVEN** die Übersicht ist geöffnet, und das Beitrittsdatum wird auf einen Tag vor dem Einsatz korrigiert
- **WHEN** der Nachtrag bestätigt wird
- **THEN** wird nichts vermerkt, und ein Hinweis sagt, dass der Einsatz nicht mehr als verfrüht gilt

### Requirement: Berechtigung zum Bestätigen
Bestätigen SHALL nur können, wer Arbeitseinsätze ändern darf. Ohne diese Berechtigung MUST der Knopf fehlen und ein direktes Absenden verweigert werden.

#### Scenario: Nur Leserecht
- **WHEN** eine Person nur Arbeitseinsätze ansehen darf
- **THEN** sieht sie die Übersicht ohne Knopf
- **AND** ein direktes Absenden wird verweigert und vermerkt nichts

### Requirement: Nicht mehr verfrühte und gelöschte Einsätze
Erfüllt ein Einsatz die Bedingungen nicht mehr, SHALL er unabhängig von seinem Status aus Übersicht und Meldung verschwinden. Eine Bestätigung MUST NOT das Löschen des Einsatzes in der Datenverwaltung verhindern.

#### Scenario: Einsatz verschoben
- **GIVEN** ein offener verfrühter Einsatz
- **WHEN** er in der Datenverwaltung einem Job innerhalb der Abolaufzeit zugeordnet wird
- **THEN** fehlt er ohne Bestätigung in Übersicht und Meldung

#### Scenario: Bestätigten Einsatz löschen
- **WHEN** ein nachgetragener Einsatz in der Datenverwaltung gelöscht wird
- **THEN** gelingt das, und er fehlt in der Übersicht

### Requirement: Tägliche Meldung
Das System SHALL täglich ab 6 Uhr eine Mail mit allen offenen verfrühten Einsätzen versenden, die ältesten zuerst, je Einsatz mit Name, Datum, Bezeichnung, Wert, Abobeginn und Link auf den Einsatz in der Datenverwaltung, dazu die Anzahl und einen Link auf die Übersicht. Ein Einsatz MUST täglich gemeldet werden, bis er bestätigt oder nicht mehr verfrüht ist. Ohne offenen Einsatz MUST NOT eine Mail versendet werden.

#### Scenario: Bis zur Bestätigung
- **GIVEN** ein offener verfrühter Einsatz
- **WHEN** die Meldung heute und morgen läuft und er danach bestätigt wird
- **THEN** nennen ihn beide Mails, die Mail von übermorgen nicht mehr

#### Scenario: Nichts offen
- **WHEN** alle verfrühten Einsätze nachgetragen sind
- **THEN** wird keine Mail versendet, und der Lauf ist erfolgreich

### Requirement: Empfänger der Meldung
Die Meldung SHALL an jedes aktive Mitglied gehen, dem «Meldung verfrühter Arbeitseinsätze erhalten» am Benutzer oder über eine Gruppe zugewiesen ist, je Person eine eigene Mail. Superuser ohne Zuweisung, Personen, die nur Arbeitseinsätze ansehen oder ändern dürfen, sowie deaktivierte Mitglieder und Benutzerkonten MUST NOT eine Mail erhalten.

#### Scenario: Zugewiesene Personen
- **GIVEN** Anna hat die Berechtigung am Benutzer, Beat über eine Gruppe
- **WHEN** ein Einsatz offen ist und die Meldung läuft
- **THEN** erhalten beide je eine Mail

#### Scenario: Superuser
- **GIVEN** zwei Superuser, nur einem ist die Berechtigung zugewiesen
- **WHEN** die Meldung läuft
- **THEN** erhält nur dieser eine Mail

#### Scenario: Niemand zugewiesen
- **WHEN** ein Einsatz offen ist und niemand die Berechtigung hat
- **THEN** wird keine Mail versendet, der Lauf ist erfolgreich, und das Protokoll hält fest, dass Empfänger fehlen

### Requirement: Protokoll der Meldung
Das Ergebnis im Protokoll SHALL die Anzahl offener Einsätze und Empfänger nennen, der Ablauf jeden offenen Einsatz mit seiner Id und der Id des Mitglieds. Namen und E-Mail-Adressen MUST in beiden fehlen, auch wenn der Versand fehlschlägt.

#### Scenario: Erfolgreiche Meldung
- **WHEN** zwei offene Einsätze an drei Personen gemeldet wurden
- **THEN** nennt das Ergebnis zwei Einsätze und drei Empfänger, der Ablauf die Ids der zwei Einsätze

#### Scenario: Versand schlägt fehl
- **WHEN** der Mailserver einen Empfänger ablehnt und seine Adresse im Fehler nennt
- **THEN** ist der Lauf fehlgeschlagen, und das Protokoll nennt den Grund ohne Adresse
