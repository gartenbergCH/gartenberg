# Design

## Context

Die API (`gartenberg/api.py`, django-ninja) hat flache Schemas und feste Abfragen. juntagrico 2.1.3 liefert `SubscriptionMembership` (`join_date`, `leave_date`), `Assignment` (`member`, `job`, `amount` als Float) mit `Job.time` (DateTime), `Share.value` (Decimal, 2 Stellen) und `SubscriptionType.required_assignments`/`trial_days`. Die Wunschliste ist für Direkt-SQL formuliert; hier gilt das ORM.

## Goals / Non-Goals

**Goals:** Daten für «Arbeitseinsätze prüfen» und «Auszahlung klären» abrufbar machen, in einer festen Zahl von Abfragen, mit derselben Zählregel wie juntagrico.

**Non-Goals:** Soll berechnen, Absenzen/Zuschläge, Paginierung, schreibende Zugriffe.

## Decisions

- **Ein Endpunkt `/members/{id}/work-history` statt Rohdaten:** Alternative `/assignments`-Liste plus `/subscriptions?member_id=`. Verworfen: Das Dashboard müsste Zeitfenster-Join, Deduplizierung und Nullzeilen selbst nachbauen und unbegrenzt Einsätze laden. Die Aggregation gehört an die Datenquelle.
- **Zählregel = juntagrico** (`assignments_in_subscription_membership`): `join_date <= Datum <= leave_date`, Einsatz gehört dem Mitglied, Summe `amount`. Das ist dieselbe Zahl, die der Koordinator in juntagrico sieht. Ohne `join_date` (Beitritt ausstehend) zählt nichts, wie `waiting()` in juntagrico.
- **Datum in Ortszeit:** `timezone.localtime(job.time).date()` (juntagrico verwendet `job__time__date` in der aktuellen Zeitzone, Europe/Zurich). UTC würde Abend-Einsätze am Grenztag falsch zuordnen.
- **Jahr = Geschäftsjahr:** `BUSINESS_YEAR_START` ist 1.1.; Kalenderjahr = Geschäftsjahr. Ein Test sichert die Annahme ab; bei geänderter Einstellung schlägt er fehl, statt stille Fehlwerte zu liefern.
- **Jahresbereich:** vom Jahr des frühesten `start_date`/`join_date` bis zum aktuellen Jahr; Jahre ohne Einsatz erscheinen mit 0. Ein gezählter Einsatz liegt immer im Bereich, weil sein Datum ≥ `join_date`.
- **Abfragen (fest, ca. 6):** (1) Mitglied (404), (2) Abos via Mitgliedschaft oder Hauptbezüger mit `select_related(depot, primary_member)` und `prefetch_related(parts__type__bundle__category, subscriptionmembership_set__member)`, (3–4) Prefetches, (5) alle Einsätze aller beteiligten Mitglieder als `values_list(id, member_id, job__time, amount)` ohne Polymorphie-Overhead, mit grobem Vorfilter `job__time__date >= frühester join_date` (Zeitzonen-sicher mit Puffer von einem Tag, exakt in Python). Fenster, Dedup (Menge nach Einsatz-ID) und Summen in Python.
- **Zahlenformat:** `Decimal` mit zwei Stellen als String für `value` und `amount`. `Assignment.amount` ist ein Float; die Summe wird über `Decimal(str(x))` gebildet und auf 2 Stellen gerundet, damit keine Gleitkomma-Reste erscheinen. Das weicht von `BillOut` (float) ab; der Unterschied steht in der OpenAPI-Beschreibung.
- **Schemas:** neues `MemberRefOut` (`id`, `first_name`, `last_name`) für den neuen Endpunkt statt `MemberOut`, weil E-Mail/Adresse hier nicht gebraucht werden. `PartOut` wird wiederverwendet; `PartTypeOut` erhält `required_assignments` und `trial_days` (additiv, auch im Abo-Endpunkt sichtbar).
- **Hauptbezüger ohne Mitgliedschaftseintrag:** wird mit `join_date` = Aktivierungsdatum (sonst `start_date`) und `leave_date` = Deaktivierungsdatum (sonst `end_date`) ergänzt, auch für die Zählung. Die Wunschliste sagt nur «Abo-Daten»; diese Wahl ist die nächstliegende.
- **OpenAPI als Vertrag:** Die Spezifikation ist die einzige Doku des Konsumenten. Umsetzung: `description` des Endpunkts (Markdown mit Zählregel, Beispielrechnung, Hinweisen zu Mitbezügern/Dedup/Absenzen/Geschäftsjahr, Leerfälle), `Field(description=…)` an jedem Feld mit Einheit und Nullbedeutung (z.B. `leave_date`: «null = offen», `count`: «Anzahl Einsätze»), `response`-Beispiel (`json_schema_extra`/`examples`), dokumentierte Fehlerantworten (`401`, `404`) und eine Ergänzung der API-Gesamtbeschreibung zum Zahlenformat. Ein Test prüft, dass Pfadbeschreibung und alle Feldbeschreibungen vorhanden sind, damit nichts unbeschrieben bleibt.
- **Mitglieds-Id:** `404` über `get_object_or_404(Member)`; kein Zugriff auf andere Mitglieder als über die Abos des angefragten Mitglieds.

## Risks / Trade-offs

- [`required_assignments` wird als Soll missverstanden] → juntagrico rechnet anteilig nach Dauer und Probedauer und addiert Zuschläge. Mitigation: `trial_days` liefern, OpenAPI-Beschreibung nennt «Soll pro Jahr, nicht anteilig»; Prüfung bleibt beim Koordinator.
- [Einsätze von Mitbezügern erscheinen in der Historie] → entspricht der juntagrico-Logik (Abo-Ebene) und der Wunschliste; Namen von Mitbezügern sind neu über die API sichtbar (Token, Protokoll, `no-store` bestehen).
- [Mitglied mit sehr vielen Einsätzen] → eine Abfrage mit vier Spalten, Aggregation im Speicher; bei einigen tausend Einsätzen unkritisch gegenüber dem 10-s-Limit.
- [Doppelte Mitgliedschaftszeilen im selben Abo] → juntagrico summiert in diesem Fall pro Zeile doppelt; hier zählt ein Einsatz je Abo einmal (Dedup nach Einsatz-ID), das ist die bewusst strengere Lesart.
- [Rundung] → Summe in Decimal, daher keine Float-Abweichungen.
