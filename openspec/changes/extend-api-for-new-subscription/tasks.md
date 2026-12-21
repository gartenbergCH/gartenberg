# Tasks

## 1. Mitgliedschaften am Abo

- [x] 1.1 In `gartenberg/api.py` `SubscriptionOut.memberships` (`list[MembershipOut]`, Beschreibung: nur erfasste Mitgliedschaften, nichts ergänzt, im Unterschied zur Work-History) ergänzen, nach `id` sortiert; `subscriptionmembership_set__member` in `_subscriptions()` vorladen. Tests in `gartenberg/tests/test_api.py` für alle Szenarien der Spec («Beitritt ausstehend», «Beigetretenes Mitglied», «Keine Mitgliedschaft erfunden», «Liste und Einzelabruf»); Abfragezahl der Liste bleibt unabhängig von der Anzahl Abos; `tooling/docker.sh test` ist grün

## 2. Rechnung: Benachrichtigung und Abos

- [x] 2.1 `BillOut.notification_sent` (Boolean) und `BillOut.subscription_ids` (aus `items__subscription_part`, distinct, aufsteigend) ergänzen; Prefetch in `_bills()` und im Abo-Prefetch `primary_member__bills` erweitern; Beschreibung von `published` («für das Mitglied veröffentlicht, nicht Versand der Benachrichtigung») und von `SubscriptionOut.bills` («alle Rechnungen des Hauptbezügers; Bezug zum Abo über `subscription_ids`») anpassen. Tests für die Szenarien der Specs `api-bill-data` und `api-subscription-data` («Veröffentlicht, Benachrichtigung noch nicht versandt», «Benachrichtigung versandt», «Rechnung mit Bestandteilen zweier Abos», «Rechnung ohne Bestandteil-Position», «Rechnung eines anderen Abos desselben Hauptbezügers»); bestehende Tests mit exaktem Vergleich von `BillOut` anpassen; Abfragezahl bleibt konstant; `tooling/docker.sh test` ist grün

## 3. Filter `not_activated`

- [x] 3.1 In `list_subscriptions` den Parameter `not_activated` (Boolean, deutsche Beschreibung mit Definition) ergänzen: `true` → `activation_date`, `cancellation_date`, `deactivation_date` alle `isnull=True`; `false` → `HttpError(422, …)`; zählt als Filter im Sinne der Filterpflicht. Tests für alle Szenarien der Spec («Nicht aktiviertes Abo», «Altes nicht aktiviertes Abo», «Kombination mit ids», «Ungültiger Wert»); `tooling/docker.sh test` ist grün

## 4. Probe-Typ und OpenAPI

- [x] 4.1 Beschreibung von `PartTypeOut.trial_days` um «`> 0` bezeichnet genau die Probe-Typen» ergänzen; Test, dass `/api/openapi.json` `memberships`, `notification_sent`, `subscription_ids`, `not_activated` und die präzisierten Beschreibungen enthält (analog `test_every_field_is_described`); `tooling/docker.sh test` ist grün

## 5. Dokumentation und Abschluss

- [x] 5.1 README: `memberships`, `notification_sent` (Abgrenzung zu `published`, kein Zeitstempel), `subscription_ids`, `not_activated=true` (`false` → 422) ergänzen; gegen die übrigen Filter gegenlesen
- [x] 5.2 `tooling/docker.sh lint` und `tooling/docker.sh test` laufen fehlerfrei; `openspec validate extend-api-for-new-subscription --strict` ist grün
- [x] 5.3 Dem Dashboard die Fertigstellung mitteilen, mit den Abweichungen: `memberships` ohne synthetische Einträge, `notification_sent` nur Boolean, `subscription_ids` statt Umdeutung von `bills`, Probe über `trial_days > 0` bestätigt
