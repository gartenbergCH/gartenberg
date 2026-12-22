# Tasks

## 1. Modell und Admin

- [x] 1.1 `ShareLoan` in `gartenberg/models.py` mit deutschem Docstring (warum eigenes Modell, kein Datensatz = nicht ausgeliehen) und Migration `0012` anlegen. Prüfung: `tooling/docker.sh manage makemigrations --check --dry-run gartenberg` meldet keine Änderungen
- [x] 1.2 Inline in `gartenberg/admin.py` gemäss Design (eine Zeile, nicht löschbar, Rechte vom Anteilschein) an `Share` registrieren. Prüfung: neue Tests in `gartenberg/tests/test_share_loan.py` grün für: setzen, entfernen, beim Erfassen setzen, bestehender Anteilschein zeigt leere Checkbox, Speichern ohne Flag legt keinen Datensatz an
- [x] 1.3 Tests zu Rechten und Abläufen ergänzen: nur `change_share` kann setzen, nur `view_share` sieht das Flag schreibgeschützt, Kündigung und Rückzahlung behalten das Flag, Löschen im Admin gelingt. Prüfung: Tests grün
- [x] 1.4 README um «Ausgeliehen» am Anteilschein ergänzen (wo setzbar, reine Information). Prüfung: Abschnitt nennt beides

## 2. API

- [x] 2.1 Tests in `gartenberg/tests/test_api.py` ergänzen: `borrowed` einzeln und in der Liste für gesetzt, nie erfasst und wieder entfernt; `test_all_dates` um das Feld erweitern; OpenAPI: Pflichtfeld, `boolean`, nicht nullbar, mit Beschreibung. Prüfung: Tests schlagen vor 2.2 fehl
- [x] 2.2 `borrowed` mit deutscher Beschreibung und Resolver an `ShareOut`, `_shares()` um `share_loan` erweitern. Prüfung: Tests aus 2.1 grün
- [x] 2.3 `test_query_count_independent_of_list_length` um Anteilscheine mit und ohne `ShareLoan` erweitern. Prüfung: grün, und schlägt ohne `share_loan` in `select_related` fehl
- [x] 2.4 README, Abschnitt «Schreibgeschützte API», `GET /api/shares/{id}`: `borrowed` mit Bedeutung aufführen. Prüfung: Abschnitt nennt das Feld

## 3. Listen «Aktive» und «Gekündigte Anteilscheine»

- [x] 3.1 Tests in `gartenberg/tests/test_share_loan.py` ergänzen, je für beide Listen: Spalte mit `ja`/`nein` für gesetzt, entfernt und nie erfasst; Kopfzelle mit Klasse `filter`; gleich viele Zellen in Kopf, Fuss und Zeile; keine Abfrage pro Zeile durch die Spalte; keine Spalte in den drei anderen Listen; ohne Recht kein Zugriff. Prüfung: Tests zur Spalte schlagen vor 3.2 fehl
- [x] 3.2 View-Unterklassen, Routen `manage/share` und `manage/share/canceled` und Template-Overrides gemäss Design umsetzen. Prüfung: Tests aus 3.1 grün
- [x] 3.3 README: Spalte beim Abschnitt zu «Ausgeliehen» aufführen. Prüfung: Abschnitt nennt beide Listen

## 4. Nachbesserungen aus der Verifikation

- [x] 4.1 Flag bei reinem Leserecht auch ohne Datensatz schreibgeschützt anzeigen. Prüfung: `test_nur_ansehen_ist_schreibgeschuetzt` für nie erfasst, `nein` und `ja` grün
- [x] 4.2 E2E-Test `e2e/tests/test_admin_shares.py` mit Screenshots: Flag setzen, beide Listen sortieren und filtern; `docs/e2e-testcases.md` nachführen. Prüfung: `tooling/docker.sh e2e` grün

## 5. Gesamtprüfung

- [x] 5.1 `tooling/docker.sh test` und `tooling/docker.sh lint` ausführen. Prüfung: beide grün
- [x] 5.2 In der Demo-Instanz das Flag im Admin setzen, beide Listen im Browser nach der Spalte filtern und sortieren und den Anteilschein über die API abrufen. Prüfung: Checkbox ohne «Hinzufügen» sichtbar, Filter `ja` zeigt nur ausgeliehene, API liefert `borrowed: true`

## Workflow follow-up

- Nach dem Deployment die ausgeliehenen Anteilscheine im Admin markieren.
- Dem Abnehmer der API Feldname und Bedeutung mitteilen, und ab wann die Markierung vollständig ist.
