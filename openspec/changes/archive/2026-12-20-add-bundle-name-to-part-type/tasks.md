# Tasks

## 1. Feld `bundle_name`

- [x] 1.1 In `gartenberg/api.py` `PartTypeOut.bundle_name` ergänzen (aus `bundle.long_name`, Beschreibung «Name des Abo-Pakets, leer ohne Paket»), Prefetch-Pfade um `parts__type__bundle` ergänzen, Docstring-Beispiel (`'type': {…}`) aktualisieren; Tests in `gartenberg/tests/test_api.py` (Einzel- und Listen-Endpunkt: «Paketname unterscheidet sich vom Typnamen», «Typ ohne Paketname») und `gartenberg/tests/test_api_work_history.py`; bestehende Tests, die `type` exakt vergleichen, anpassen; prüfen mit `tooling/docker.sh test`
- [x] 1.2 Test, dass kein zusätzliches N+1 entsteht (Abfragezahl der Liste unabhängig von der Anzahl Bestandteile, analog zu bestehenden Tests, sofern vorhanden); `tooling/docker.sh test`

## 2. Filter `part_bundle_name_contains`

- [x] 2.1 In `list_subscriptions` den Filter `part_bundle_name_contains` (`min_length=1`, deutsche Beschreibung, `type__bundle__long_name__icontains`) analog zu `part_type_name_contains` ergänzen; Tests für die Szenarien der Spec (Nachholeinsatz mit `member_id`, Teilstring/Schreibung, einmaliges Erscheinen, Typname-Filter unverändert, leerer Wert `422`); `tooling/docker.sh test`
- [x] 2.2 Test, dass `/api/openapi.json` Feld und Filter beschreibt (analog `test_every_field_is_described` und der bestehenden Filterlisten-Prüfung in `test_api.py`); `tooling/docker.sh test`

## 3. Dokumentation und Abschluss

- [x] 3.1 README: Filter `part_bundle_name_contains` bei `/api/subscriptions` und `bundle_name` am Typ ergänzen; Eintrag gegen die übrigen Filter gegenlesen
- [x] 3.2 `tooling/docker.sh lint` und `tooling/docker.sh test` laufen fehlerfrei; `openspec validate add-bundle-name-to-part-type --strict` ist grün
- [x] 3.3 `ANFORDERUNG-gartenberg-api-paketname.md` entfernen und dem Dashboard die Fertigstellung mitteilen (Felder `type.bundle_name`, Filter `part_bundle_name_contains`)
