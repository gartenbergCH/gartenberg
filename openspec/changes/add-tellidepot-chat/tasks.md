# Tasks

## 1. Wiederkehrende Aufgaben

- [x] 1.1 `gartenberg/jobs/registry.py` mit `@daily_job` und Fälligkeit, `autodiscover_modules('scheduled')` in `GartenbergConfig.ready()`. Prüfung: Tests in `gartenberg/tests/test_jobs.py` zu «Tägliche Ausführung» inklusive Sommerzeit; doppelter Name wird abgewiesen
- [x] 1.2 Modell `JobRun` mit Eindeutigkeit auf Aufgabe und Tag, Migration, schreibgeschützter Admin. Prüfung: `makemigrations --check` ohne Änderung; Tests zu Einsicht mit und ohne Berechtigung und gesperrtem Ändern
- [x] 1.3 `gartenberg/jobs/runner.py`: fällige Aufgaben, Sperre, Protokoll, Fehlermail, Aufräumen nach 90 Tagen. Prüfung: Tests zu «Kein doppelter Lauf» (auch mit bereits angelegtem Lauf), «Aufgaben sind voneinander unabhängig», «Protokoll» und «Fehlermeldung» inklusive scheiterndem Mailversand
- [x] 1.4 Kommando `run_jobs [name]`. Prüfung: Tests zu «Auslösen von Hand»
- [x] 1.5 `remind_members` erweitern. Prüfung: Tests zu «Einsatz-Erinnerungen bleiben unabhängig»; `get_commands()['remind_members']` ist `gartenberg`; Aufruf mit `--skip-checks` wie im Hosting läuft durch
- [x] 1.6 README-Abschnitt «Wiederkehrende Aufgaben»: Auslöser und Abhängigkeit vom Cronjob des Hostings, Protokoll, Fehlermail, Start von Hand, Anleitung für eine neue Aufgabe. Prüfung: Eine nach Anleitung angelegte Testaufgabe läuft mit `tooling/docker.sh manage run_jobs <name>`; danach wieder entfernen

## 2. Abgleich Tellidepot

- [ ] 2.1 Modell `TellidepotChatEntry` mit Berechtigung `manage_tellidepot` und `CheckConstraint`, Migration, `TELLIDEPOT_NAME` in `settings.py`. Prüfung: `makemigrations --check` ohne Änderung; Test, dass ein Eintrag ohne Nummer und ohne Markierung abgewiesen wird
- [ ] 2.2 `gartenberg/tellidepot.py`: Zugehörige, Pausierende, Nummernvergleich und `chat_overview`. Prüfung: Tests in `gartenberg/tests/test_tellidepot.py` zu «Zugehörigkeit zum Depot», «Pausierende Mitglieder», «Chatstatus», «WhatsApp-Nummer», «Gelöschte Mitglieder» und «Fehlendes Depot», dazu eine Person mit beendeter und laufender Mitgliedschaft; gleiche Zahl Abfragen bei 2 und 10 Personen
- [ ] 2.3 Bestätigungen mit Prüfung von Status und Nummer. Prüfung: Tests zu «Bestätigen» und «Überholte Bestätigung», jede nicht vorgesehene Kombination von Status und Aktion ändert nichts

## 3. Seite

- [ ] 3.1 Views, Routen `manage/depot/telli` und `manage/depot/telli/confirm`, Template mit beiden Tabellen und Hinweisen. Prüfung: Tests zu «Übersicht», «Fehlendes Depot», Zugriff auf beide Routen mit und ohne Berechtigung; GET auf die Bestätigung wird abgewiesen
- [ ] 3.2 Menü-Override `gartenberg/templates/juntagrico/menu/admin/depots.html`. Prüfung: Tests zu allen Szenarien von «Menüeintrag und Zugriff»
- [ ] 3.3 README-Abschnitt «Tellidepot»: Seite, Status, Berechtigung und wer die Mail erhält, Verhalten bei Umbenennung des Depots; Eintrag in der Liste der angepassten Seiten. Prüfung: Angaben stimmen mit der Spezifikation überein

## 4. Tägliche Meldung

- [ ] 4.1 Aufgabe `tellidepot-chat` in `gartenberg/scheduled.py` (Startstunde 6), Mail-Template, Empfänger, Löschen verwaister Markierungen. Prüfung: Tests zu «Tägliche Meldung», «Empfänger der Meldung» und «Gelöschte Mitglieder»; das Protokoll enthält keine Personendaten
- [ ] 4.2 Mail in der Demo prüfen: `tooling/docker.sh demo`, Depot «Aarau Telli» und Mitglied mit Adresse aus der Whitelist anlegen, Berechtigung zuweisen, `docker compose exec juntagrico ./manage.py remind_members --skip-checks` nach 06:00 ausführen. Prüfung: genau eine Mail in MailHog, Link öffnet die Seite, zweiter Aufruf versendet nichts

## 5. E2E

- [ ] 5.1 Depot «Aarau Telli» als Fixture im `Dockerfile` nach `generate_testdata` laden. Prüfung: Seite in der Demo ohne Hinweis auf ein fehlendes Depot; bestehende E2E-Tests zu Depotwahl und Depotlisten bleiben grün
- [ ] 5.2 `e2e/pages/admin_tellidepot_page.py` und `e2e/tests/test_admin_tellidepot.py` (vorher `docs/e2e-reference.md` lesen): ein Abo ins Tellidepot verschieben, über das Menü öffnen, Eintragen bestätigen, Mobilnummer ändern und bestätigen, Abo zurückverschieben und Austragen bestätigen; Screenshots an den Schlüsselmomenten. `docs/e2e-testcases.md` ergänzen. Prüfung: neuer Test grün, auch bei zweimaligem Lauf hintereinander

## 6. Gesamtprüfung

- [ ] 6.1 `tooling/docker.sh test`, `tooling/docker.sh lint` und `tooling/docker.sh e2e` ausführen. Prüfung: alle grün, E2E-Laufzeit unter 4 Minuten
- [ ] 6.2 Seite mit dem Produktionsstand (`tooling/docker.sh dump-up`, Postgres) öffnen und die Personen mit der Tellidepot-Seite des Dashboards vergleichen, bei gleichem Datenstand. Prüfung: gleiche Personen und Nummern, jede Abweichung ist begründet

## Workflow follow-up

- Nach dem Deployment die Schritte 1 bis 4 des Migration Plan in design.md ausführen und am Folgetag Protokoll und Mail prüfen.
- Im Dashboard Teilschritt und Seite entfernen (Repository gartenberg-dashboard).
