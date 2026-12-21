# Proposal

## Why

Das Dashboard (Prozess «Neues Abo», UC-022) braucht die Anteilscheine eines bestimmten Mitglieds. `GET /api/shares` kennt nur `ids`, `cancelled_since` und `not_paid_back_before`; ohne Mitgliedsfilter müsste das Dashboard alle Anteilscheine laden und selbst filtern. Die Anforderung stammt als Feedback vom Abnehmer zur Change `extend-api-for-new-subscription`.

## Kritische Beurteilung der Anforderung

- **Berechtigt, wird umgesetzt.** Der Filter ist trivial, additiv und konsistent: `GET /api/bills` und `GET /api/subscriptions` kennen bereits `member_id`. Ohne ihn lädt das Dashboard den ganzen Bestand an Anteilscheinen (inkl. IBAN und Adresse), obwohl es nur die eines Mitglieds braucht; der Filter reduziert damit auch die übertragenen personenbezogenen Daten.
- **Nachvollziehbarkeit:** Die genannte Datei `API-ANFORDERUNGEN-NEUES-ABO.md` liegt nicht im Repo, und der Filter war in der ursprünglichen Anforderung nicht enthalten (sie nannte fünf Punkte, keiner betraf Anteilscheine). Die Beurteilung stützt sich deshalb auf das Feedback allein. Das Dashboard meldet selbst, der Prozess sei auch ohne Filter umsetzbar; es handelt sich um eine Effizienzanforderung, nicht um eine Blockade.
- **Semantik:** Ein Anteilschein gehört genau einem Mitglied (`Share.member`), anders als bei Abos gibt es keine Haupt-/Mitbezüger-Frage. `member_id` filtert auf `Share.member_id`, inklusive gekündigter und zurückbezahlter Anteilscheine (keine implizite Datumsfilterung, analog `bills`).

## What Changes

Rein additiv, schreibgeschützt.

- `GET /api/shares` erhält den optionalen Filter `member_id` (Integer). Zählt als Filter im Sinne der Filterpflicht, UND-kombinierbar mit `ids`, `cancelled_since` und `not_paid_back_before`. Nicht numerische Werte ergeben `422`; ein unbekanntes Mitglied ergibt eine leere Liste.

## Capabilities

### New Capabilities
Keine.

### Modified Capabilities
- `api-list-queries`: Filter `member_id` für Anteilscheine.

## Impact

- Code: `gartenberg/api.py` (`list_shares`), `gartenberg/tests/test_api.py`, README.
- Keine Migration, keine Änderung bestehender Felder oder Filter.
- Nach der Umsetzung dem Dashboard die Fertigstellung mitteilen.
