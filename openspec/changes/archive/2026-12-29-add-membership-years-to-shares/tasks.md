# Tasks

## 1. Spalte «Mitgliedschaftsjahre»

- [x] 1.1 Template-Filter `years_since` in `gartenberg/templatetags/gartenberg/membership.py` gemäss Design. Prüfung: Tests in `gartenberg/tests/test_membership_years.py` mit festem Datum grün für `4.8` (12.03.2022 bis 29.12.2026), Jahrestag `5.0`, heute `0.0`, Wert über 10, kein Datum (leer) und Dezimalpunkt trotz Sprache `de`
- [x] 1.2 Tests zur Liste in derselben Datei: Nachbarspalten «Kontakt» und «Bestellt am», Klasse `filter`, gleich viele Zellen in Kopf, Fuss und Zeile; Wert bei aktiver, gekündigter und erneuter Mitgliedschaft; leere Zelle ohne, mit beantragter und mit beendeter Mitgliedschaft; gleicher Wert bei zwei Anteilscheinen; keine Spalte in den vier anderen Listen; keine Abfrage pro Zeile. Hilfsfunktionen aus `test_share_loan.py` wiederverwenden statt kopieren. Prüfung: Tests zur Spalte schlagen vor 1.3 fehl
- [x] 1.3 `membership_since` in `ActiveSharesView` und Spalte in `gartenberg/templates/juntagrico/manage/share/show.html` umsetzen, Kommentare in View und Template nachführen. Prüfung: Tests aus 1.2 und die bestehenden in `test_share_loan.py` grün
- [x] 1.4 README: Spalte in der Liste der Anpassungen und mit kurzem Abschnitt (Berechnung ab Aktivierung der aktiven Mitgliedschaft, leer ohne aktive Mitgliedschaft, Korrektur im Admin). Prüfung: Angaben stimmen mit der Spezifikation überein

## 2. E2E

- [x] 2.1 Zuerst `docs/e2e-reference.md` lesen. Page Object `AdminShareListPage` für beliebige Spalten öffnen und in `e2e/tests/test_admin_shares.py` einen Test ergänzen: Aktivierungsdaten zweier Mitgliedschaften im Admin auf rund 9 und 10 Jahre zurücksetzen, Liste nach Zahlenwert sortieren und filtern; Screenshots an den Schlüsselmomenten. `docs/e2e-testcases.md` ergänzen. Prüfung: neuer und bestehender Test in der Datei grün

## 3. Gesamtprüfung

- [x] 3.1 `tooling/docker.sh test`, `tooling/docker.sh lint` und `tooling/docker.sh e2e` ausführen. Prüfung: alle grün, E2E-Laufzeit unter 4 Minuten
- [x] 3.2 Liste mit dem Produktionsstand (`tooling/docker.sh dump-up`, Postgres) öffnen. Prüfung: Stichprobe von drei Werten stimmt mit den Aktivierungsdaten im Admin überein, Anteilscheine ohne aktive Mitgliedschaft haben eine leere Zelle
