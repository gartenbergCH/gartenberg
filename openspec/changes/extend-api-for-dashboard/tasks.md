# Tasks

## 1. Schemas und Einzel-Endpunkte erweitern

- [x] 1.1 `MemberOut`, `PartOut` (mit `type: {id, name}`), erweitertes `BillOut` (`date`, `member_id`) in `gartenberg/api.py`; Test: `GET /api/bills/{id}` liefert `date` und `member_id`
- [x] 1.2 `SubscriptionOut` um `end_date`, `notes`, `primary_member`, `parts`, `bills` (Bills des Hauptbezügers, sortiert) erweitern; Tests: Abo mit/ohne Hauptbezüger, mit Probe- und regulärem Bestandteil, fremde Rechnung fehlt
- [x] 1.3 `ShareOut` um `notes` und `member` erweitern; Test: Felder vorhanden, `notes` leer als `""`
- [x] 1.4 Bestehende Tests anpassen, falls sie das exakte Antwort-JSON prüfen

## 2. Sammel-Endpunkte

- [x] 2.1 `GET /api/subscriptions` mit `cancelled_since`, `created_since`; Tests je Filter, leeres Ergebnis, `422` ohne Filter und bei ungültigem Datum
- [x] 2.2 `GET /api/shares` mit `cancelled_since`; Tests analog
- [x] 2.3 `GET /api/bills` mit `paid`, `member_id`, `since`; Tests für `paid=false` und `member_id`+`since`
- [x] 2.4 `ids`-Parameter (kommagetrennt, max. 100, unbekannte Ids ausgelassen, `422` bei ungültig/zu viele) für alle drei Pfade; Tests inkl. Kombination mit Filter
- [x] 2.5 `@paginate(LimitOffsetPagination)` mit Standard-Limit 100 und Maximum 500 für alle drei Sammel-Endpunkte (Antwort `{items, count}`); Tests: 150 Treffer ergeben 100 Items und `count=150`, `offset=100` die restlichen 50, `limit=501` gibt `422`
- [x] 2.6 Abfragen optimieren (`select_related`/`prefetch_related`); Test mit `assertNumQueries`, dass die Zahl der Abfragen nicht mit der Listenlänge wächst

## 3. Zugriff und OpenAPI

- [x] 3.1 Test: Sammel-Endpunkte ohne/mit falschem Token ergeben `401` und werden protokolliert
- [x] 3.2 Test: OpenAPI enthält die Sammel-Pfade und die neuen Felder (`primary_member`, `parts`, `bills`, `member`)
- [x] 3.3 Parameter und Felder im OpenAPI-Dokument auf Deutsch beschreiben (Summary/Description)

## 4. Dokumentation und Abschluss

- [x] 4.1 README: neue Felder, Sammel-Endpunkte und Filter mit `curl`-Beispielen; Hinweis auf personenbezogene Daten
- [x] 4.2 `tooling/docker.sh test` und `tooling/docker.sh lint` grün; E2E-Laufzeit unverändert (Baseline ≤ 4 Minuten)
