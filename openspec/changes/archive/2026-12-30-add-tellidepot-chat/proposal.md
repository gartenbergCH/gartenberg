# Proposal

## Why

Wer im WhatsApp-Chat des Depots Aarau Telli ein- und auszutragen ist, zeigt heute das separate gartenberg-dashboard anhand einer nächtlichen Kopie der Betriebsdaten. Das Dashboard wird schrittweise abgelöst; nach Kennzahlen und Arbeitseinsätzen folgt das Tellidepot. Damit kommt erstmals eine Aufgabe dazu, die von selbst läuft, und weitere Batchjobs des Dashboards sollen folgen.

## What Changes

- Neuer Eintrag «Tellidepot» im Adminmenü unter «Depots»: Mitglieder des Depots Aarau Telli mit Kontaktangaben und Chatstatus, dazu die Personen, die noch aus dem Chat auszutragen sind.
- Bestätigen auf der Seite: eingetragen, kein WhatsApp (und zurück), Nummer geändert, ausgetragen.
- Neue Berechtigung «Tellidepot verwalten» für Menüeintrag und Seite.
- Tägliche Mail mit den offenen Mutationen an alle, denen die Berechtigung am Benutzer oder über eine Gruppe zugewiesen ist. Superuser ohne Zuweisung erhalten keine.
- Grundlage für wiederkehrende Aufgaben: Fälligkeit, höchstens ein Lauf pro Tag, Protokoll in der Datenverwaltung, Mail bei einem Fehler. Ausgelöst wird sie vom bestehenden stündlichen Cronjob «Mitglieder an Einsätze erinnern» des Hostings.

Abweichungen vom Dashboard (UC-004, UC-009):

- Der Status wird aus Betriebsdaten und letzter Bestätigung berechnet statt bei jedem Aufruf nachgeführt.
- Bestätigt wird genau die angezeigte Nummer. Hat sie sich inzwischen geändert, wird die Bestätigung abgewiesen.
- Fehlt das Depot in der Datenverwaltung, etwa nach einer Umbenennung, erscheint ein Hinweis, statt dass alle Personen als auszutragen gelten.
- Die Zuordnung alter Einträge über die E-Mail-Adresse entfällt.

Nicht enthalten: Import der Chatstatus aus dem Dashboard (der Startbestand wird einmal von Hand bestätigt), Entfernen der Funktion im Dashboard (anderes Repository), weitere Batchjobs, wöchentliche oder monatliche Aufgaben.

## Capabilities

### New Capabilities

- `tellidepot-chat`: Abgleich der Teilnehmenden des Depot-Chats mit den Mitgliedern des Depots Aarau Telli, inklusive täglicher Meldung.
- `scheduled-jobs`: Ausführung, Protokoll und Fehlermeldung wiederkehrender Aufgaben.

### Modified Capabilities

Keine.

## Impact

- Code: neues Paket `gartenberg/jobs/`, neues Modul `gartenberg/tellidepot.py`, Kommandos unter `gartenberg/management/commands/` (`run_jobs` und eine Erweiterung von juntagricos `remind_members`), Templates für Seite, Mails und Menü, Route, Admin, Einstellungen.
- Datenbank: zwei Migrationen mit je einer Tabelle (Aufgabenläufe, Chat-Einträge) und der Berechtigung.
- Betrieb: keine Änderung an den Cronjobs. «Mitglieder an Einsätze erinnern» muss aktiv bleiben. Nach dem Deployment Startbestand bestätigen, Berechtigung zuweisen und die Meldung im Dashboard abschalten.
- Personendaten: Wer «Tellidepot verwalten» hat, sieht Name, E-Mail-Adresse und Telefonnummern der Mitglieder dieses Depots, auch ohne weitere Rechte.
- Tests und Doku: Django-Tests, ein E2E-Test mit Testdepot, `docs/e2e-testcases.md`, README.
- Keine neue Abhängigkeit, keine Änderung an der API oder an juntagrico.
