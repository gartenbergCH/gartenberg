# Tasks

## 1. Aufzeichnung

- [x] 1.1 `DepotChange` in `gartenberg/models.py` gemäss Design (deutscher Docstring: warum eigenes Modell, Status abgeleitet) mit Schema-Migration `0013` und Datenmigration für ausstehende Änderungen. Prüfung: `tooling/docker.sh manage makemigrations --check --dry-run gartenberg` meldet nichts; ein Test der Datenmigration deckt Abo mit, ohne und mit identischem `future_depot` ab
- [x] 1.2 Tests in `gartenberg/tests/test_depot_change.py` für alle Szenarien der Aufzeichnung schreiben, über die echten Wege: View des Mitglieds (aktives und wartendes Abo), Bestätigung in der Verwaltung, Admin-Formular. Dazu doppelte Bestätigung mit veralteter Instanz und `update_fields` ohne Depotfelder. Prüfung: Tests schlagen vor 1.3 fehl
- [x] 1.3 `pre_save`/`post_save`-Empfänger mit den drei Regeln des Designs in eigenem Modul umsetzen und in `gartenberg/apps.py` anbinden. Prüfung: Tests aus 1.2 grün
- [x] 1.4 Tests für Fehler beim Aufzeichnen (Abo gespeichert, Fehler protokolliert), Löschen eines Abos im Admin und Löschen eines nicht mehr verwendeten Depots. Prüfung: grün

## 2. API

- [x] 2.1 Tests in `gartenberg/tests/test_api.py`: Einzelabruf in jedem Status, gelöschtes Depot, `404`, `401`; Liste mit jedem Filter, Kombination, `ids`, Paginierung, `422` ohne Filter, bei unbekanntem Status und ungültigem Datum; `changed_since` an der Tagesgrenze in Ortszeit; OpenAPI beschreibt Endpunkte, Felder und Filter samt Beginn der Aufzeichnung. Prüfung: Tests schlagen vor 2.2 fehl
- [x] 2.2 `DepotChangeOut` und beide Endpunkte in `gartenberg/api.py` mit deutschen Beschreibungen umsetzen, API-Beschreibung um Depotänderungen ergänzen. Prüfung: Tests aus 2.1 grün
- [x] 2.3 `test_query_count_independent_of_list_length` um Depotänderungen erweitern. Prüfung: grün, und schlägt ohne `select_related` fehl
- [x] 2.4 README, Abschnitt «Schreibgeschützte API»: Endpunkte, Felder, Status und Filter; Beginn der Aufzeichnung mit der Einführung, empfohlene Abfrage mit `changed_since` und Abgleich über `id` und `status`, keine Erfassung bei direktem SQL. Prüfung: Abschnitt nennt alle Punkte

## 3. Gesamtprüfung

- [x] 3.1 `tooling/docker.sh test`, `tooling/docker.sh lint` und `openspec validate add-depot-changes-to-api --strict` ausführen. Prüfung: alle grün
- [x] 3.2 Mit dem Produktionsstand (`tooling/docker.sh dump-up`, Postgres) migrieren, einen Wechsel melden, bestätigen und einen direkt im Admin vornehmen. Prüfung: `/api/depot-changes?changed_since=<heute>` liefert beide mit richtigem Status und richtigen Depots

## 4. Nachbesserungen aus der Verifikation

- [x] 4.1 Nicht aufgezeichnete Anwendung nachholen statt als zurückgezogen führen, gleichzeitige Bestätigung nur einmal aufzeichnen. Prüfung: `test_verpasste_anwendung_wird_nachgeholt` und `test_gleichzeitige_bestaetigung` schlagen vorher fehl und sind danach grün
- [x] 4.2 Logger `gartenberg` in `LOGGING` ergänzen, damit Fehler beim Aufzeichnen im Anwendungsprotokoll stehen. Prüfung: Logger hat die konfigurierten Handler, `tooling/docker.sh test` grün

## Workflow follow-up

- Dem Abnehmer der API Endpunkt, Status und den Zeitpunkt der Einführung mitteilen.
