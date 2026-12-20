# Proposal

## Why

Das Dashboard (UC-017 BR-018, UC-019, UC-020) soll bei Anteilschein-Kündigungen automatisch erkennen, ob für das Folgejahr ein Abo-Bestandteil «Einsatz nachholen» zugewiesen ist (`API-ANFORDERUNG-einsatz-nachholen.md`). Die Anforderung geht davon aus, dass Bestandteile ein eigenes `start_date`/`end_date` haben und `work-history` künftige Abos eventuell auslässt. Der Abgleich mit juntagrico 2.1.3 und `gartenberg/api.py` zeigt: das stimmt so nicht. Ohne Klärung würde die API ein Feld erfinden, das es in juntagrico nicht gibt, und das Dashboard den Zeitraum falsch ableiten.

## What Changes

Alles bleibt schreibgeschützt und rückwärtskompatibel.

### Prüfung der vier Punkte

1. **Künftige Abos und Bestandteile: bereits erfüllt.** `work-history` filtert nicht nach Datum; es liefert jedes Abo, in dem das Mitglied Hauptbezüger ist oder eine Mitgliedschaft hat, und alle Bestandteile (auch nicht aktivierte). Es fehlt nur die ausdrückliche Zusicherung in der Spec und ein Test dafür.
2. **`start_date`/`end_date` je Bestandteil: wird nicht umgesetzt.** In juntagrico ist `SubscriptionPart` ein `SimpleStateModel` und kennt nur `creation_date`, `activation_date`, `cancellation_date`, `deactivation_date`. `start_date`/`end_date` («Gewünschtes Start-/Enddatum») gibt es nur am **Abo**; es sind Wunschdaten, `end_date` wird nur beim Kündigen gesetzt. Ein Bestandteil-`start_date` «aus dem Abo» wäre eine Ableitung, die das Dashboard mit den bereits gelieferten Abo-Feldern selbst bilden kann, und sie würde `end_date = null` als «offen» statt «31.12.» ausgeben. Stattdessen wird die Bedeutung der Daten in OpenAPI und Spec festgehalten (siehe unten).
3. **Typ: bereits erfüllt.** `type.id` und `type.name` werden geliefert (`PartTypeOut`). `type.id` ist der stabile Schlüssel; der Name ist frei editierbar.
4. **Filter auf der Abo-Liste: halb vorhanden.** `part_type_name_contains` gibt es bereits. Neu: Filter `member_id` auf `GET /api/subscriptions` (Hauptbezüger oder Mitglied des Abos), damit `?member_id=…&part_type_name_contains=Einsatz nachholen` ohne die Zähllogik von `work-history` auskommt.

### Zeitraum eines Bestandteils (Klarstellung, Dashboard-Regel)

In juntagrico kann ein Bestandteil `activation_date`/`deactivation_date` in der Zukunft haben (Zustand «wartend», bis das Aktivierungsdatum erreicht ist). Voraussetzung: das Abo ist selbst aktiviert (juntagrico lehnt einen aktivierten Bestandteil in einem nicht aktivierten Abo ab). Die API soll das beschreiben und das Dashboard so rechnen:

- **Beginn:** `parts[].activation_date`, falls gesetzt (auch in der Zukunft), sonst `subscription.start_date` (Wunschstart; Standard in juntagrico ist der 1.1. des nächsten Geschäftsjahrs).
- **Ende:** `parts[].deactivation_date`, sonst `subscription.deactivation_date`, sonst `subscription.end_date`, sonst **offen**.
- Ein offenes Ende heisst «nicht begrenzt», nicht «31.12.». Soll «Einsatz nachholen» das ganze Jahr laufen, muss der Koordinator `deactivation_date` 31.12. am Bestandteil setzen; fehlt es, soll das Dashboard das anzeigen statt zu raten.

## Capabilities

### New Capabilities
Keine.

### Modified Capabilities
- `api-member-work-history`: Zusicherung für künftige und nicht aktivierte Abos/Bestandteile; OpenAPI beschreibt die Bedeutung der Daten und die Ableitung des Zeitraums.
- `api-list-queries`: neuer Filter `member_id` auf `GET /api/subscriptions`.

## Impact

- Code: `gartenberg/api.py` (Filter `member_id`, Beschreibungen von `parts`/Datumsfeldern), `gartenberg/tests/test_api_work_history.py`, `gartenberg/tests/test_api.py`, README.
- Nach der Umsetzung `API-ANFORDERUNG-einsatz-nachholen.md` entfernen (wie bei der früheren Wunschliste) und dem Dashboard die Klarstellung mitteilen.
- Keine Migration, keine Änderung an bestehenden Feldern.
