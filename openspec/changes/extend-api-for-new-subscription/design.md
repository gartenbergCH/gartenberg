# Design

## Context

Siehe proposal.md. `_subscriptions()` in `gartenberg/api.py` lädt Hauptbezüger, Depot, Bestandteile und die Rechnungen des Hauptbezügers vor. `MembershipOut`/`MemberRefOut` existieren (Work-History). `BillOut` wird von `/api/bills`, `/api/bills/{id}` und `SubscriptionOut.bills` verwendet; `_bills()` lädt `member` und `payments` vor. Filter `open_part_change` zeigt das Muster für «nur `true`».

## Goals / Non-Goals

**Goals:**
- Dem Dashboard belastbare Nachweise für «Abo aktivieren» (Beitrittsdatum) und «Rechnung erstellen» (veröffentlicht + Benachrichtigung, Bezug zum Abo) liefern.
- Nicht aktivierte Abos direkt abfragbar machen.

**Non-Goals:**
- Kein Zeitstempel für den Benachrichtigungsversand (nicht vorhanden, kein Patch an juntagrico-billing).
- Keine Umdeutung von `SubscriptionOut.bills`.
- Keine Schreibzugriffe, keine Prozesslogik («Neues Abo» bleibt im Dashboard).

## Decisions

- **`memberships` ohne Ergänzung.** Die Work-History ergänzt den Hauptbezüger synthetisch, weil sie Einsatzzeiträume berechnen muss. Hier ginge es um Nachweise: ein abgeleitetes `join_date` wäre ein falscher Beleg. Daher werden die Zeilen von `SubscriptionMembership` 1:1 ausgegeben (`MembershipOut` wiederverwendet), sortiert nach `id`. Alternative verworfen: gemeinsame Ergänzungslogik; die unterschiedliche Semantik wird in beiden OpenAPI-Beschreibungen ausgewiesen. Prefetch: `subscriptionmembership_set__member`, damit die Abfragezahl unabhängig von der Anzahl Abos bleibt.
- **`notification_sent` als Boolean durchreichen**, `published` unverändert, nur Beschreibung korrigiert («zugestellt» war missverständlich). Kein `notification_sent_at`: das Modell hat keinen Zeitstempel.
- **`subscription_ids` statt `subscription_id` und statt Umdeutung von `bills`.** Eine Rechnung kann Bestandteile mehrerer Abos enthalten (ein Mitglied, mehrere Abos), `bills` am Abo ist heute «alle Rechnungen des Hauptbezügers» und vertraglich so spezifiziert. Berechnung aus `BillItem.subscription_part.subscription_id` im Speicher aus einem Prefetch (`items__subscription_part`, nur `subscription_id` wird gebraucht), distinct und sortiert. Der Prefetch gilt für `_bills()` und den Prefetch der Abos (`primary_member__bills`).
- **`not_activated`** analog `open_part_change`: `true` → `activation_date`, `cancellation_date`, `deactivation_date` alle `isnull=True`; `false` → `HttpError(422, …)`; ohne Altersgrenze. Gleiche Filterpflicht-Zählung über `_filtered`.
- **Probe-Erkennung:** nur Beschreibung (`trial_days > 0`), kein Code.

## Risks / Trade-offs

- [Mehr Daten je Abo/Rechnung] → additive Felder, Prefetch statt N+1; bestehender Test zur Abfragezahl wird um die neuen Felder erweitert. Antwortzeit bleibt im Rahmen (NFR 10 s bei 500 Einträgen); bei Bedarf messen.
- [`subscription_ids` leer bei noch nicht berechneten Bestandteilen] → gewollt; ohne Position kein Nachweis.
- [Dashboard verwechselt `published` und `notification_sent`] → Beschreibungen und README grenzen beides ab; Antwort an den Abnehmer erklärt es.
- [Keine Mitgliedschaft für ein Abo erfasst] → leere Liste; das Dashboard erkennt «Abo aktivieren» dann nicht (gewollt, UC-012 BR-003).
