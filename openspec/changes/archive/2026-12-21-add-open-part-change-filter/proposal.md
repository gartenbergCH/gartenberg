# Proposal

## Why

Das Dashboard führt einen Prozess für **Aboänderungen** (UC-021): ein Abo, bei dem ein Bestandteil gekündigt und gleichzeitig ein neuer erfasst ist. Um die offenen Fälle zu finden, müsste es heute alle aktiven Abos samt Bestandteilen laden (mehrere hundert) und selbst auswerten, denn kein bestehender Filter sieht Daten *am Bestandteil* (`part_type_name_contains` und `part_bundle_name_contains` prüfen nur den Typ-/Paketnamen). Die Anforderung stammt von einem Abnehmer (`API-ANFORDERUNGEN-ABOAENDERUNG.md`).

## Kritische Beurteilung der Anforderung

- **Anforderung 1 (Filter «offene Änderung»): berechtigt, wird umgesetzt – als benannter Filter `open_part_change`**, nicht als die vorgeschlagenen zwei generischen Filter. Begründung im Design. Ohne serverseitigen Filter ist die Abfrage nicht sinnvoll lösbar; das Ergebnis ist klein (einige wenige Abos), der Lastgewinn gross.
- **Anforderung 2 (`parts[].id`): berechtigt, billig, wird umgesetzt.** Heute fehlt die Id am Bestandteil (nur `type.id`). Zwei gleichartige Bestandteile eines Abos (gleicher Typ) sind sonst nicht unterscheidbar. Dass das Dashboard ohne sie auskommt, ist kein Grund, sie zu verweigern; sie ist rein additiv.
- **Kategorie-/Typ-Filter («Gemüse», ohne «probe»): wird bewusst nicht umgesetzt** (Frage 3). Ein Abo-weiter Kategoriefilter wäre irreführend (Gemüse-Teil gekündigt + Hofprodukt «neu» träfe zu); ein korrekter, am selben Bestandteil ausgewerteter Filter würde Dashboard-Fachlogik («probe» im Namen) in die API ziehen. Weil das Ergebnis von `open_part_change` ohnehin klein ist, filtert das Dashboard die wenigen Treffer selbst.
- **Begründung der Anforderung korrigiert:** Die Anforderung nennt als Grund, Hofprodukte würden «nie aktiviert» und gälten sonst dauerhaft als neu. Das trifft nicht zu: jeder Bestandteil wird aktiviert (bestätigt vom Betrieb). Der Filter braucht diese Einschränkung nicht; ein Hofprodukt-Bestandteil ohne Daten ist ein regulär noch nicht aktivierter, neuer Bestandteil. Die Einschränkung auf «Gemüse» ohne «probe» bleibt eine Entscheidung des Dashboards.
- **Antworten auf die Fragen:** (1) `ids` und `not_deactivated_before` sind bereits UND-kombinierbar, der neue Filter ebenso. (2) `parts` wird immer vollständig geliefert, auch bei nicht aktivierten Bestandteilen (bestehende Spec «Künftige und nicht aktivierte Abos und Bestandteile»). (3) Nein, und nicht geplant.

## What Changes

Rein additiv und rückwärtskompatibel, schreibgeschützt.

- `GET /api/subscriptions` erhält den optionalen Filter `open_part_change` (Boolean). Bei `true` nur Abos, die kein `cancellation_date` tragen, mindestens einen Bestandteil mit `cancellation_date` und leerem `deactivation_date` haben **und** mindestens einen Bestandteil mit leerem `activation_date`, `cancellation_date` und `deactivation_date`. Die beiden Bestandteil-Bedingungen dürfen auf verschiedene Bestandteile zutreffen (ein neuer Bestandteil ist per Definition nicht der wegfallende). Zählt als Filter im Sinne der Filterpflicht, kombinierbar mit allen übrigen Filtern und `ids`; die Antwort enthält wie immer alle `parts`.
- `open_part_change=false` wird abgelehnt (`422`): die Verneinung ist nicht verlangt und wäre ein Filter «alle ausser diesen» mit fragwürdigem Nutzen. Siehe Design.
- `parts[]` (`PartOut`) erhält das Feld `id` (Id des Bestandteils). Gilt damit auch für `GET /api/members/{id}/work-history`.

## Capabilities

### New Capabilities
Keine.

### Modified Capabilities
- `api-list-queries`: neuer Filter `open_part_change` auf `GET /api/subscriptions`.
- `api-subscription-data`: `parts[]` enthält zusätzlich `id`.
- `api-member-work-history`: `parts[]` der Historie enthält zusätzlich `id`.

## Impact

- Code: `gartenberg/api.py` (`PartOut.id`, Filter in `list_subscriptions`, Beschreibungen, Docstring-Beispiel der Historie), `gartenberg/tests/test_api.py`, `gartenberg/tests/test_api_work_history.py`, README.
- Keine Migration, keine Änderung bestehender Felder oder Filter. Prefetch unverändert (`id` liegt am Bestandteil selbst).
- Nach der Umsetzung `API-ANFORDERUNGEN-ABOAENDERUNG.md` entfernen (Vorgehen wie bei früheren Anforderungsdateien) und dem Dashboard die Fertigstellung mitteilen.
