# Tasks

## 1. Grundlage in den Aufgaben

- [ ] 1.1 `weekly_job` und `monthly_job` in `gartenberg/jobs/registry.py` gemäss design.md, Docstrings von Registry und `JobRun` anpassen. Prüfung: Tests in `gartenberg/tests/test_jobs.py` zu «Wöchentliche Ausführung», «Monatliche Ausführung» und «Wöchentliche Aufgabe nach einem Fehler», dazu Jahreswechsel (Woche mit Montag im Vorjahr) und Sommerzeit; bestehende Tests unverändert grün
- [ ] 1.2 `mail_to_permission` gibt `Mailing(recipients, text)` zurück, vier Aufrufer umstellen. Prüfung: Tests in `test_jobs.py` zur Zahl der Empfänger mit und ohne Zuweisung; `test_tellidepot.py`, `test_brevo_*.py` und `test_early_assignments.py` ohne Änderung grün
- [ ] 1.3 Sechs Berechtigungen an `JobRun`, Modell `FirstSignupNotice`, Migration. Prüfung: `tooling/docker.sh manage makemigrations --check` ohne Änderung; Test, dass sich ein gemeldetes Mitglied in der Datenverwaltung ohne zusätzliches Recht löschen lässt
- [ ] 1.4 `docs/betrieb.md`: Abschnitt «Tägliche Aufgaben» auf wöchentliche und monatliche erweitern, samt Nachholen nach Ausfall und Start von Hand nach einem Fehler. Prüfung: Angaben stimmen mit der Spezifikation `scheduled-jobs` überein

## 2. Meldungen zu Arbeitseinsätzen

- [ ] 2.1 Ersteinschreibungen in `gartenberg/reports/assignments.py` mit Mail-Template und Aufgabe `first-signups`. Prüfung: Tests in `gartenberg/tests/test_reports_assignments.py` zu allen Szenarien von «Meldung von Ersteinschreibungen» und «Ersteinschreibung nur einmal melden»
- [ ] 2.2 Nicht gepinnte Einsätze mit Mail-Template und Aufgabe `unpinned-jobs`. Prüfung: Tests zu «Meldung nicht gepinnter Einsätze» und «Angaben je nicht gepinntem Einsatz», Link je nach Art des Einsatzes, gleiche Zahl Abfragen für das Ermitteln der Erfassung bei 2 und 10 Einsätzen
- [ ] 2.3 Besetzung der Ernteverteilung mit `DISTRIBUTION_JOB_TYPES`, Mail-Template und monatlicher Aufgabe `distribution-staffing`. Prüfung: Tests zu «Besetzung der Ernteverteilung», «Angaben zur Besetzung» und «Festgelegte Jobarten», Einsatz am Monatsletzten um 23:30 Schweizer Zeit, unbegrenzte Plätze
- [ ] 2.4 `docs/betrieb.md`: `DISTRIBUTION_JOB_TYPES` bei den Umbenennungen ergänzen. Prüfung: Name und Werte entsprechen `settings.py`

## 3. Meldung inkonsistenter Abos

- [ ] 3.1 `gartenberg/reports/subscriptions.py` mit Mail-Template und Aufgabe `inconsistent-subscriptions`. Prüfung: Tests in `gartenberg/tests/test_reports_subscriptions.py` zu allen Szenarien; «Beitritt nachträglich verschoben» über das Formular der Datenverwaltung, damit ein künftiges juntagrico, das den Fall abweist, auffällt und die Meldung entfallen kann

## 4. Meldungen zu Zahlungen

- [ ] 4.1 Unbezahlte Anteilscheine in `gartenberg/reports/payments.py` mit Mail-Template und wöchentlicher Aufgabe `unpaid-shares`. Prüfung: Tests in `gartenberg/tests/test_reports_payments.py` zu «Meldung unbezahlter Anteilscheine»
- [ ] 4.2 Unbezahlte Rechnungen mit Mail-Template und wöchentlicher Aufgabe `unpaid-bills`. Prüfung: Tests zu «Meldung unbezahlter Rechnungen» und «Angaben je Rechnung»

## 5. Gemeinsame Regeln und Übersicht

- [ ] 5.1 Tests über alle sechs Meldungen: eigene Berechtigung je Aufgabe, nur diese führt zu einer Mail, Superuser ohne Zuweisung erhält keine, mit Zuweisung genau eine, keine Mail ohne Anlass, Ergebnis und Ablauf ohne Namen und E-Mail-Adressen. Prüfung: Tests grün, je Meldung ein Unterfall
- [ ] 5.2 README: Funktion mit ein bis zwei Sätzen, sechs Berechtigungen in der Tabelle, Hinweis auf nötige Rechte für die Links. Prüfung: Bezeichnungen entsprechen der Migration

## 6. Gesamtprüfung und Beispielmails

- [ ] 6.1 `tooling/docker.sh test`, `tooling/docker.sh lint` und `tooling/docker.sh e2e`. Prüfung: alle grün, E2E-Dauer nicht deutlich über den bisherigen rund 3 Minuten. Kein neuer E2E-Test: Es gibt keine neue Seite, den Start von Hand deckt der Test zum Kontaktsync ab
- [ ] 6.2 Alle sechs Meldungen mit dem Produktionsstand ausführen (`tooling/docker.sh dump-up`, Mails nur an MailHog), ohne Zuweisung und danach mit. Prüfung: kein Fehlschlag, die Jobarten der Ernteverteilung werden gefunden, die Besetzung des Folgemonats stimmt mit der Einsatzliste überein; danach `dump-stop`
- [ ] 6.3 Beispielmails in der Demo: `tooling/docker.sh demo`, Fälle für alle sechs Meldungen anlegen (dazu die Jobarten der Ernteverteilung), einem Mitglied mit der Whitelist-Adresse `gartenberg-test@uhlme.ch` alle sechs Berechtigungen zuweisen, die sechs Aufgaben mit `run_jobs <name>` starten. Prüfung: in MailHog genau sechs Mails, der Superuser `test` erhält ohne Zuweisung keine, ein Link je Mail öffnet die richtige Seite. Die Demo bleibt für die Abnahme laufen, http://localhost:8025
