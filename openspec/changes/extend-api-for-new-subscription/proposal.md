# Proposal

## Why

Das Dashboard führt einen Prozess «Neues Abo» (UC-022, nur lesend). Er erkennt die Schritte «Abo aktivieren» und «Rechnung erstellen» anhand der API. Zwei dafür nötige Nachweise fehlen heute (Beitrittsdatum der Abomitgliedschaft, versandte Benachrichtigung der Rechnung), die Zuordnung Rechnung ↔ Abo ist nicht belastbar, und noch nicht aktivierte Abos lassen sich nicht direkt abfragen. Die Anforderung stammt von einem Abnehmer (Analyse vom 2026-12-21 gegen `/api/openapi.json`).

## Kritische Beurteilung der Anforderung

Gegen den Code und den juntagrico-Referenzcode (`.reference-src/`) geprüft:

- **1. `memberships` am Abo: berechtigt, wird umgesetzt – mit einer Abweichung.** `MembershipOut` existiert schon (Work-History). Dort ergänzt die API für den Hauptbezüger **synthetisch** einen Eintrag (`join_date` = Aktivierungsdatum, sonst `start_date`), wenn keiner existiert. Für den Prozess wäre das schädlich: ein erfundenes `join_date` wäre genau der «Nachweis», den UC-012 BR-003 verlangt. `SubscriptionOut.memberships` liefert deshalb **nur tatsächlich vorhandene** Mitgliedschaften, ohne Ergänzung. Das Beitrittsdatum liegt in juntagrico an `SubscriptionMembership.join_date` (`null` = Beitritt ausstehend).
- **2. «Benachrichtigung versandt»: berechtigt, aber nur als Boolean.** juntagrico-billing kennt zwei getrennte Felder an `Bill`: `published` (für das Mitglied sichtbar gemacht) und `notification_sent` (Boolean, wird per Admin-Aktion gesetzt; kein Zeitstempel). `published` ist heute in der OpenAPI-Beschreibung als «Dem Mitglied zugestellt» falsch beschrieben und wird korrigiert. `notification_sent` wird als Boolean ausgeliefert. **`notification_sent_at` wird nicht umgesetzt:** es gibt keinen Zeitstempel in juntagrico-billing, und die Pakete werden hier nicht gepatcht. Ein erfundener Wert (z. B. `updated_at`) wäre irreführend.
  - Folge: Die bestehende Beschreibung «zugestellt» und der Filter `published` (Spec «Filter für Rechnungen», Szenario «Mahnkandidaten») bleiben im Verhalten unverändert; nur der Text wird präzisiert. Hinweis an das Dashboard: «zugestellt» ≠ `published`.
- **3. Zuordnung Rechnung ↔ Abo: Problem berechtigt, vorgeschlagene Lösung nicht übernommen.** `SubscriptionOut.bills` liefert bewusst **alle Rechnungen des Hauptbezügers** (bestehende Spec «Rechnungen am Abo»); die Aussage «genau die Rechnungen des Abos» wäre eine inkompatible Verhaltensänderung für bestehende Abnehmer (z. B. Rechnungen eines Mitglieds mit mehreren Abos, Rechnungen ohne Abo-Bezug). Stattdessen additiv: `BillOut.subscription_ids` (Ids der Abos, deren Bestandteile auf der Rechnung stehen, über `BillItem.subscription_part`). Eine Rechnung kann Bestandteile mehrerer Abos tragen, deshalb eine Liste statt einem einzelnen `subscription_id`. Der Abnehmer filtert `bills` selbst nach `subscription_ids`. Die Beschreibung von `bills` wird klargestellt.
  - Grenze: Rechnungen ohne Bestandteil-Positionen (Zuschläge, freie Positionen) und noch nicht berechnete Bestandteile haben kein Abo → `[]`. Das ist gewollt (kein Nachweis → nichts erkannt).
- **4. Filter `not_activated`: berechtigt, wird umgesetzt**, nach dem Muster von `open_part_change` (nur `true`, sonst `422`). Ohne ihn müsste das Dashboard seitenweise den ganzen Bestand laden; die Treffermenge ist klein.
- **5. Probeabo: bestätigt, keine Änderung.** In juntagrico gilt `trial_days > 0` als Probe-Typ (`SubscriptionPart.is_trial`, `SubscriptionType.next_regular_end_date`). Das Dashboard kann `parts[].type.trial_days > 0` statt des Namens «probe» verwenden. Wird in der Feldbeschreibung festgehalten.

## What Changes

Rein additiv und rückwärtskompatibel, schreibgeschützt.

- `SubscriptionOut` (`GET /api/subscriptions/{id}` und Liste) erhält `memberships`: alle vorhandenen Mitgliedschaften (`member`, `join_date`, `leave_date`), ohne synthetische Ergänzung.
- `BillOut` (`/api/bills`, `/api/bills/{id}`, `subscriptions[].bills`) erhält `notification_sent` (Boolean) und `subscription_ids` (Liste). Beschreibungen von `published` und `SubscriptionOut.bills` werden präzisiert.
- `GET /api/subscriptions` erhält den Filter `not_activated=true`: Abo ohne `activation_date`, `cancellation_date` und `deactivation_date`. Zählt als Filter im Sinne der Filterpflicht; `false` → `422`.
- Beschreibung von `PartTypeOut.trial_days` hält fest, dass `> 0` genau die Probe-Typen bezeichnet.

## Capabilities

### New Capabilities
Keine.

### Modified Capabilities
- `api-subscription-data`: `memberships` am Abo; Klarstellung `bills`; `trial_days`.
- `api-bill-data`: `notification_sent`, `subscription_ids`, präzisierte Beschreibung `published`.
- `api-list-queries`: Filter `not_activated`.

## Impact

- Code: `gartenberg/api.py` (Schemas, Filter, Prefetch `subscriptionmembership_set__member` und `items__subscription_part`), `gartenberg/tests/test_api.py`, README.
- Keine Migration, keine Änderung bestehender Felder oder Filter. Abfragezahl bleibt unabhängig von der Anzahl der Abos (Prefetch, bestehende Prüfung).
- Nach der Umsetzung dem Dashboard antworten: Punkt 1, 2 (nur Boolean), 3 (`subscription_ids` statt Umdeutung von `bills`), 4, 5 bestätigt.
