# Tasks

## 1. Feld `parts[].id`

- [x] 1.1 In `gartenberg/api.py` `PartOut.id` (Beschreibung «Id des Bestandteils») ergänzen und im Docstring-Beispiel der Historie (`WORK_HISTORY_EXAMPLE`) eintragen; Tests in `gartenberg/tests/test_api.py` (zwei Bestandteile desselben Typs haben verschiedene `id`; Einzel- und Listen-Endpunkt liefern dieselbe `id`) und `gartenberg/tests/test_api_work_history.py` (gleiche `id` wie am Abo-Endpunkt); bestehende Tests mit exaktem Vergleich von `parts` anpassen; `tooling/docker.sh test` ist grün

## 2. Filter `open_part_change`

- [x] 2.1 In `list_subscriptions` den Parameter `open_part_change` (Boolean, deutsche Beschreibung mit der vollständigen Definition und dem Hinweis, dass alle Bestandteile berücksichtigt werden) ergänzen: `true` → Abo ohne `cancellation_date` UND `pk__in` je einer Unterabfrage auf `SubscriptionPart` für «wegfallend» und «neu»; `false` → `HttpError(422, …)`; Zählung als Filter im Sinne der Filterpflicht. Verifikation: Tests für alle Szenarien der Spec («Offene Änderung», «Nur wegfallender», «Nur neuer», «Bereits deaktivierter», «Aktivierung zählt nicht als neu», «Gekündigtes Abo», Kombination mit `ids` und `not_deactivated_before`, einmaliges Erscheinen, `false` → 422); `tooling/docker.sh test` ist grün
- [x] 2.2 Test, dass `/api/openapi.json` den Filter und `parts[].id` beschreibt (analog `test_every_field_is_described` und der bestehenden Filterlisten-Prüfung in `test_api.py`); Abfragezahl der Liste bleibt unabhängig von der Zahl der Bestandteile (bestehende Prüfung, falls vorhanden); `tooling/docker.sh test` ist grün

## 3. Dokumentation und Abschluss

- [x] 3.1 README: `open_part_change=true` bei `/api/subscriptions` (Definition, alle Bestandteile berücksichtigt, `false` → 422) und `parts[].id` ergänzen; gegen die übrigen Filter gegenlesen
- [x] 3.2 `tooling/docker.sh lint` und `tooling/docker.sh test` laufen fehlerfrei; `openspec validate add-open-part-change-filter --strict` ist grün
- [x] 3.3 `API-ANFORDERUNGEN-ABOAENDERUNG.md` entfernen und dem Dashboard die Fertigstellung mitteilen (Filter `open_part_change`, Feld `parts[].id`, Antworten auf die drei Fragen)
