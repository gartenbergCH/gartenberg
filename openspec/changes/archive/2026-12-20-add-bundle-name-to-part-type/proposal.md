# Proposal

## Why

Das Dashboard (UC-017 BR-018, Schritt «Arbeitseinsatz zur Nachholung zuweisen») erkennt eine Nachholung an einem Bestandteil «Einsatz nachholen». In juntagrico ist das aber der Name des **Abo-Pakets** (`SubscriptionBundle.long_name`), der Abo-Typ heisst nur «1 Einsatz». `type.name` und `part_type_name_contains` finden das Abo 520 deshalb nie (`ANFORDERUNG-gartenberg-api-paketname.md`); der Schritt bleibt dauerhaft offen. «1 Einsatz» allein als Kriterium wäre fragil.

## What Changes

Rein additiv und rückwärtskompatibel, schreibgeschützt.

- `type` eines Bestandteils (`PartTypeOut`) erhält das Feld `bundle_name`: Name des Abo-Pakets des Typs (`long_name`), `""` ohne Paket. Erscheint überall, wo `type` ausgeliefert wird (`/api/subscriptions`, `/api/subscriptions/{id}`, Arbeitseinsatz-Historie).
- `GET /api/subscriptions` erhält den optionalen Filter `part_bundle_name_contains` (`minLength: 1`): mindestens ein Bestandteil, dessen Typ zu einem Paket gehört, dessen Name den Text enthält (ohne Gross-/Kleinschreibung). Kombinierbar mit den übrigen Filtern und zählt als Filter im Sinne der Filterpflicht.
- `part_type_name_contains` bleibt unverändert (die in der Anforderung genannte Alternative, diesen Filter auf den Paketnamen auszuweiten, wird nicht umgesetzt, weil sie das Verhalten bestehender Aufrufer ändern würde).

Einschätzung: sinnvoll und klein. Das Paket ist in juntagrico die fachlich führende Bezeichnung, der Typname ist nur die Grösse; der Aufwand liegt bei einer Feldauflösung und einem Filter nach dem Muster von `category` und `part_type_name_contains`.

## Capabilities

### New Capabilities
Keine.

### Modified Capabilities
- `api-subscription-data`: `parts[].type` enthält zusätzlich `bundle_name`.
- `api-member-work-history`: `parts[].type` der Historie enthält zusätzlich `bundle_name`.
- `api-list-queries`: neuer Filter `part_bundle_name_contains` auf `GET /api/subscriptions`.

## Impact

- Code: `gartenberg/api.py` (`PartTypeOut.bundle_name`, Filter, Beschreibungen, Docstring-Beispiel), `gartenberg/tests/test_api.py`, `gartenberg/tests/test_api_work_history.py`, README.
- Das Paket wird bereits über `parts__type__bundle__category` vorgeladen; `bundle` selbst muss in die Prefetch-Pfade aufgenommen werden, wo nötig (kein zusätzliches N+1).
- Keine Migration, keine Änderung bestehender Felder.
- Nach der Umsetzung `ANFORDERUNG-gartenberg-api-paketname.md` entfernen und dem Dashboard die Fertigstellung mitteilen (Folgearbeit dort).
