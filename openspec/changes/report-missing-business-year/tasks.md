# Tasks

## 1. Meldung des fehlenden Geschäftsjahrs

- [x] 1.1 Berechtigung `receive_missing_business_year` an `JobRun` samt Migration `0028` (`tooling/docker.sh manage makemigrations gartenberg`). Prüfung: Die Migration enthält nur `AlterModelOptions`, `gartenberg/tests/test_migrations.py` ist grün
- [x] 1.2 `gartenberg/reports/business_year.py`, Mail-Template `missing_business_year.txt` und wöchentliche Aufgabe `missing-business-year` gemäss design.md, Docstring von `gartenberg/reports/__init__.py` ergänzen. Prüfung: Tests in `gartenberg/tests/test_reports_business_year.py` zu allen Szenarien der Spezifikation `business-year-report` mit festem Datum, dazu ein abweichender Jahresbeginn für den Zeitraum in der Mail
- [x] 1.3 Meldung in `REPORTS` von `gartenberg/tests/test_reports.py` aufnehmen, `add_cases` und `test_ohne_anlass` gemäss design.md anpassen. Prüfung: Die gemeinsamen Regeln (nur die eigene Berechtigung, Superuser nur mit Zuweisung, Rhythmus, Protokoll ohne Personendaten) sind für alle sieben Meldungen grün
- [x] 1.4 README: Meldung unter «Neue Funktionen», Berechtigung in der Tabelle, nötiges Recht für den Link. Prüfung: Die Bezeichnung entspricht der Migration

## 2. Gesamtprüfung

- [x] 2.1 `tooling/docker.sh test` und `tooling/docker.sh lint`. Prüfung: beide grün. Kein neuer E2E-Test: Es gibt keine neue Seite, den Start von Hand deckt der Test zum Kontaktsync ab
- [x] 2.2 Beispielmail in der Demo (`tooling/docker.sh demo`): Geschäftsjahr entfernen, falls die Demodaten eines anlegen, einem Mitglied mit Whitelist-Adresse die Berechtigung zuweisen, `run_jobs missing-business-year` starten, danach das Geschäftsjahr über den Link anlegen und erneut starten. Prüfung: In MailHog genau eine Mail, der Superuser `test` erhält ohne Zuweisung keine, der zweite Lauf meldet nichts
