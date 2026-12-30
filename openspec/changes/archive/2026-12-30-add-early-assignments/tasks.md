# Tasks

## 1. Gemeinsamer Versand an Zugewiesene

- [x] 1.1 `mail_to_permission` in `gartenberg/jobs/recipients.py` gemäss design.md. Prüfung: Tests in `gartenberg/tests/test_jobs.py` zu Zuweisung am Benutzer und über eine Gruppe, Superuser mit und ohne Zuweisung, deaktiviertem Mitglied und Konto, fehlender Zuweisung und Versandfehler ohne Adresse im Text
- [x] 1.2 `tellidepot.py`, `brevo/blocked.py` und `brevo/sync.py` darauf umstellen. Prüfung: `test_tellidepot.py` und `test_brevo_*.py` grün, geändert höchstens Formulierungen; kein direkter `EmailBuilder`-Aufruf mehr in diesen drei Modulen

## 2. Verfrühte Einsätze ermitteln und bestätigen

- [x] 2.1 Modell `EarlyAssignmentEntry` mit Berechtigung `receive_early_assignments`, Migration. Prüfung: `tooling/docker.sh manage makemigrations --check` ohne Änderung; Test, dass sich ein bestätigter Einsatz in der Datenverwaltung mit dem Recht zum Löschen von Einsätzen löschen lässt
- [x] 2.2 `early_assignments()` in `gartenberg/early_assignments.py`. Prüfung: Tests in `gartenberg/tests/test_early_assignments.py` zu allen Szenarien von «Verfrühter Arbeitseinsatz» und «Abobeginn», Vergleich mit `annotate_assignment_counts` an den Randtagen, ausstehender Beitritt ohne Datum, Bezeichnung bei wiederkehrendem und einmaligem Einsatz
- [x] 2.3 Bestätigen mit den drei Ausgängen bestätigt, bereits nachgetragen, nicht mehr verfrüht. Prüfung: Tests zu «Nachtrag bestätigen» und «Überholte Bestätigung», Name bei Konto ohne Mitglied

## 3. Seite

- [x] 3.1 Views, Routen und Template `gartenberg/early_assignments.html`. Prüfung: Tests zu «Übersicht», «Reihenfolge», «Berechtigung zum Bestätigen», «Nicht mehr verfrühte und gelöschte Einsätze», Zugriff mit und ohne Recht; GET auf die Bestätigung wird abgewiesen; gleiche Zahl Abfragen bei 2 und 10 Einsätzen
- [x] 3.2 Menüpunkt «Verfrüht» in `gartenberg/templates/juntagrico/menu/admin/assignments.html`. Prüfung: Tests zu «Menüpunkt und Zugriff»

## 4. Tägliche Meldung

- [x] 4.1 Aufgabe `early-assignments` in `gartenberg/scheduled.py` (Startstunde 6) und Mail-Template `gartenberg/mails/early_assignments.txt`. Prüfung: Tests zu «Tägliche Meldung», «Empfänger der Meldung» und «Protokoll der Meldung»
- [x] 4.2 README-Abschnitt «Verfrühte Arbeitseinsätze»: Regel, Nachtragen und Bestätigen, die Berechtigung für die Mail und die Rechte für die Seite, Superuser; Liste der Menüanpassungen ergänzen. Prüfung: Angaben stimmen mit der Spezifikation überein
- [x] 4.3 Mail in der Demo prüfen: `tooling/docker.sh demo`, verfrühten Einsatz anlegen, Berechtigung einem Mitglied mit Adresse aus der Whitelist zuweisen, `docker compose exec juntagrico ./manage.py run_jobs early-assignments`. Prüfung: genau eine Mail in MailHog, der Superuser `test` erhält ohne Zuweisung keine, beide Links öffnen die richtige Seite

## 5. E2E

- [x] 5.1 `e2e/pages/admin_early_assignments_page.py` und `e2e/tests/test_admin_early_assignments.py` (vorher `docs/e2e-reference.md` lesen): verfrühten Einsatz herstellen, Seite über das Menü öffnen, Zeile prüfen, Nachtrag bestätigen, Status mit Name und Zeitpunkt prüfen; Screenshots an den Schlüsselmomenten. `docs/e2e-testcases.md` ergänzen. Prüfung: neuer Test grün, auch bei zweimaligem Lauf hintereinander

## 6. Gesamtprüfung

- [x] 6.1 `tooling/docker.sh test`, `tooling/docker.sh lint` und `tooling/docker.sh e2e` ausführen. Prüfung: alle grün, E2E-Laufzeit unter 4 Minuten
- [x] 6.2 Seite mit dem Produktionsstand (`tooling/docker.sh dump-up`) öffnen und mit dem Dashboard vergleichen. Prüfung: gleiche Einsätze und Abobeginne (Dump vom 30.12.2026: 3 Einsätze), jede Abweichung ist begründet

## Workflow follow-up

- Nach dem Deployment die Schritte 2 und 3 des Migration Plan in design.md ausführen und am Folgetag Protokoll und Mail prüfen.
- Im Dashboard Teilaufgabe und Seite entfernen (Repository gartenberg-dashboard).
