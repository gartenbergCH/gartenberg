# Proposal

## Why

Das separate gartenberg-dashboard begleitet sieben mehrstufige Abläufe (Probeabo, Mahnung, Abo-Kündigung, Anteilschein-Kündigung, Aboänderung, neues Abo, Depotänderung). Es wird schrittweise abgelöst, die Prozesse sind der grösste verbleibende Teil. Damit nicht alles auf einmal umzieht, entsteht zuerst die gemeinsame Grundlage; die einzelnen Prozesse folgen je in einem eigenen Change.

## What Changes

- **Prozesse im Code definieren:** Eine Definition legt fest, wann ein Prozess beginnt und wann er hinfällig ist, welche Schritte er hat, wovon jeder Schritt abhängt, für welchen Fall er gilt, wann er fällig ist, ob er von Hand, automatisch oder durch eine Mail erledigt wird, welche Angaben er verlangt und welche Informationen er zeigt. Fehlerhafte Definitionen verhindern den Start der Anwendung.
- **Neue Seiten «Prozesse»:** Übersicht mit Filtern, Ansicht eines einzelnen Prozesses mit allen Handlungen, Ablaufdiagramme aller Prozessarten.
- **Neue Berechtigung «Prozesse bearbeiten»:** Nur wem sie am Benutzer oder über eine Gruppe zugewiesen ist, sieht Menüpunkt und Seiten. Superuser zu sein genügt nicht.
- **Zuweisung:** Ein Prozess lässt sich jeder Person mit dieser Berechtigung zuweisen.
- **Stündliche Aufgabe «Prozesse abgleichen und starten»:** bringt laufende Prozesse auf den Stand der Betriebsdaten und startet neue, bei jedem Auslösen des bestehenden Cronjobs. Mit Vorschau.
- **Tägliche Aufgabe «Prozesse melden und aufräumen»:** meldet ab 6 Uhr neue, fällige und hinfällig gewordene Prozesse und löscht beendete 24 Monate nach ihrem Ende. Mit Vorschau.
- **Stündliche Aufgaben** als neue Art neben täglichen, wöchentlichen und monatlichen. Schlägt eine mehrmals hintereinander fehl, geht nur beim ersten Mal eine Fehlermail hinaus.
- **Fehlermails gehen nicht verloren:** Liess sich eine nicht versenden, holt das nächste Auslösen sie nach. Auch abgebrochene Läufe werden gemeldet.
- **Neue Berechtigung «Meldung nicht zugewiesener Prozesse erhalten»:** bestimmt, wer die Mail zu Prozessen ohne zuständige Person erhält.
- **Mailvorlagen in der Datenverwaltung:** Betreff und HTML-Text mit grafischem Editor und Variablen, immer für eine einzelne Person. Aus einem Schritt heraus lässt sich die Mail vor dem Versand prüfen und anpassen.
- **Beilagen:** An der Vorlage hinterlegte Dateien gehen immer alle mit jeder Mail dieser Art mit. Erlaubt sind PDF, PNG und JPEG, zusammen höchstens 10 MB je Vorlage.
- **Beispielprozess** für Demo, E2E- und Django-Tests. In der Produktion ist er nicht vorhanden; die Übersicht bleibt dort leer, bis der erste echte Prozess folgt.

Abweichungen vom Dashboard:

- Massgebend sind die aktuellen Daten in derselben Datenbank. Gartenberg-API, Störungshinweise und «Live prüfen» entfallen.
- Neue Prozesse startet die stündliche Aufgabe (oder «Jetzt ausführen»), nicht mehr das Öffnen der Übersicht.
- Je Person höchstens eine Mail pro Tag statt getrennter Mails für neue, fällige und abgebrochene Prozesse. Die wöchentliche Meldung liegengebliebener Schritte entfällt: Ein Schritt ohne eigene Regel wird 7 Tage nach seiner Freigabe fällig.
- Zuständige ergeben sich aus der Berechtigung statt aus einer gepflegten Liste, die Empfänger für nicht zugewiesene Prozesse aus einer Berechtigung statt aus einer Adresse.
- Bleibt in einer Mail eine Variable ohne Wert, wird der Versand abgewiesen statt nur rot markiert.
- Die separate Aufgabenliste entfällt; die Übersicht zeigt alle offenen Schritte je Prozess.

Nicht enthalten: die sieben Prozesse selbst samt Vorlagentexten, Änderungs- und Auszahlungsliste, Übernahme laufender Prozesse aus dem Dashboard, Abschalten im Dashboard (anderes Repository).

## Capabilities

### New Capabilities

- `processes`: Ablauf eines begleiteten Prozesses (Schritte, Übergänge, Prüfungen, Fälligkeit, Ende), Zugriff, Seiten, Zuweisung.
- `process-automation`: Aufgaben, die Prozesse stündlich abgleichen und starten sowie täglich melden und löschen.
- `process-mails`: Mailvorlagen mit Variablen und Beilagen sowie Versand aus einem Prozessschritt.

### Modified Capabilities

- `scheduled-jobs`: stündliche Ausführung, höchstens ein automatischer Lauf je Stunde, keine wiederholten Fehlermails bei stündlichen Aufgaben, Nachholen nicht versendeter Fehlermails.

## Impact

- Code: neues Paket `gartenberg/processes/`, Modelle, Admin für die Vorlagen, Routen unter `manage/processes`, Menü-Override, `hourly_job` in `gartenberg/jobs/`, Registrierung in `gartenberg/scheduled.py`, Editor-Profil in `settings.py`.
- Datenbank: Migrationen mit fünf Tabellen, zwei Berechtigungen und der Stunde am Aufgabenlauf.
- Betrieb: Nach dem Deployment passiert nichts, bis die Berechtigungen zugewiesen sind und der erste Prozess definiert ist. Neue Umgebungsvariable für den Beispielprozess, nur für Demo und E2E.
- Personendaten: Prozesse enthalten Namen und Notizen, längstens 24 Monate über ihr Ende hinaus. Das Protokoll der Aufgaben nennt nur Ids.
- Tests und Doku: Django-Tests, ein E2E-Test, README, `docs/betrieb.md`.
- Keine neue Abhängigkeit, keine Änderung an juntagrico.
