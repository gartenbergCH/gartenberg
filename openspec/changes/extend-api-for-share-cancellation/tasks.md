# Tasks

## 1. Anteilschein

- [x] 1.1 `ShareOut.value` (Decimal, zwei Stellen, als String serialisiert) in `gartenberg/api.py`. Tests: Einzel- und Listenabruf (`"250.00"`, `"100.50"`), `paid_date` unverändert

## 2. Bestandteil-Typ

- [x] 2.1 `PartTypeOut.required_assignments` und `trial_days`. Tests: regulärer und Probe-Typ am Abo-Endpunkt, bestehende Felder unverändert

## 3. Work-History

- [x] 3.1 Schemas `MemberRefOut`, `MembershipOut`, `HistorySubscriptionOut`, `AssignmentSubscriptionOut`, `AssignmentYearOut`, `WorkHistoryOut` (Beträge als String mit zwei Stellen, deutsche Beschreibungen)
- [x] 3.2 Endpunkt `GET /api/members/{id}/work-history`: Abos über Mitgliedschaft oder Hauptbezüger, Sortierung `start_date`, `id`; Mitgliedschaften mit Ergänzung des Hauptbezügers; Bestandteile wie am Abo-Endpunkt; `404` bei unbekanntem Mitglied
- [x] 3.3 Aggregation: Einsätze in einer Abfrage laden, Zeitfenster pro Mitglied und Abo (inklusive Grenzen, Ortszeit, ohne `join_date` kein Zählen), Jahres- und Abosummen, Dedup nach Einsatz-ID, Jahre ohne Einsatz mit `"0.00"`
- [x] 3.4 OpenAPI-Beschreibung des Endpunkts: Markdown-Text mit Zählregel (Fenster inklusive, Ortszeit, Mitbezüger, Dedup, Absenzen/Zuschläge nicht berücksichtigt, Jahr = Geschäftsjahr, Jahre ohne Einsatz, Hauptbezüger-Ergänzung), Beispielantwort, dokumentierte `401`/`404`
- [x] 3.5 Tests: Mitglied mit zwei Abos, Mitbezüger mit Teilzeitfenster, Jahr ohne Einsätze, Grenztage (`join_date`/`leave_date` inklusive, ein Tag davor/danach), Einsatz um 23:30 Ortszeit, überlappende Mitgliedschaften (Dedup), Mitglied ohne Abo, Hauptbezüger ohne Mitgliedschaftseintrag, kein `email` in der Antwort, `401` ohne Token, `404` bei unbekanntem Mitglied
- [x] 3.6 `assertNumQueries`-Test: gleiche Abfragezahl bei 2 und 20 Einsätzen; Test, dass `BUSINESS_YEAR_START` 1.1. ist (sonst Jahr = Kalenderjahr falsch)

## 4. OpenAPI, Dokumentation, Abschluss

- [x] 4.1 Feldbeschreibungen (Deutsch, mit Einheit und Bedeutung von `null`) für alle neuen Felder; `value` (CHF, String mit zwei Stellen), `required_assignments` («Soll pro Jahr, nicht anteilig; ohne Zuschläge/Absenzen»), `trial_days`; API-Gesamtbeschreibung um die Zahlenformate (Rechnungen Float, `value`/`amount` String) ergänzen
- [x] 4.2 OpenAPI-Test: neuer Pfad samt Schema im Dokument, Pfadbeschreibung enthält Zählregel, jedes Feld der neuen Schemas hat eine nicht leere Beschreibung, Beispiel und `401`/`404` vorhanden
- [x] 4.3 README: Feld `value`, Endpunkt, Zählregel in einem Satz, Datenschutzhinweis (Namen der Mitbezüger), Beispielaufruf
- [x] 4.4 `API-ERWEITERUNG-ANTEILSCHEIN-KUENDIGUNG.md` entfernen (Inhalt ist in den Specs)
- [x] 4.5 `tooling/docker.sh test` und `tooling/docker.sh lint` grün; E2E-Laufzeit unverändert (Baseline ≈ 2:27, Abbruch deutlich darüber)
