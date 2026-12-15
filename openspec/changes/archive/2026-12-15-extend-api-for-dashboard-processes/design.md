# Design

## Context

`gartenberg/api.py` (django-ninja) hat Sammel- und Einzel-Endpunkte für Abos, Anteilscheine und Rechnungen. `_filtered()` wendet `ids` und Filter als gleichnamige Django-Lookups (UND) an und lehnt Aufrufe ohne Einschränkung mit `422` ab. `BillOut` wird auch in `SubscriptionOut.bills` verwendet; `MemberOut` in `ShareOut.member` und `SubscriptionOut.primary_member`. Quellen (juntagrico-Referenzcode): `Bill.published`, `Bill.amount`, `Payment.amount` (`related_name='payments'`), `Bill.member`; `Subscription.creation_date` (nullable), `start_date` (nicht null), `depot` (nicht null); `Member.addr_*`, `Member.notes`; Kategorie über `SubscriptionType.bundle.category` (Kategorie nullable, `SET_NULL`). Motivation: siehe proposal.md.

## Goals / Non-Goals

**Goals:**
- Alle Wünsche der API-Abnehmer (Probeabo-, Mahnungs- und Kündigungsprozesse) rückwärtskompatibel und ohne N+1-Abfragen.
- `ShareOut` bleibt schlank.

**Non-Goals:**
- Schreibende Endpunkte, weitere Felder bei `ShareOut`, neue Sortierungen.

## Decisions

- **`open_amount` = `amount` − Summe der `Payment.amount`, auf 2 Stellen gerundet**: Beträge sind Gleitkommazahlen; ohne Rundung entstünden Werte wie `50.25000000000001`. Berechnet aus einem Prefetch auf `payments` (kein Aggregat in der Abfrage nötig, da Einzelobjekte und Listen ohnehin Python-seitig serialisiert werden). `amount` bleibt unverändert.
- **`BillOut.member` als `MemberOut`** (schlank: Id, Name, E-Mail): `select_related('member')` bei allen Rechnungsabfragen, auch im Prefetch `primary_member__bills` des Abos. `member_id` bleibt.
- **Neues Schema `MemberDetailOut(MemberOut)`** mit `addr_street`, `addr_zipcode`, `addr_location`, `notes` nur für `SubscriptionOut.primary_member`. Alternative: `MemberOut` erweitern – verworfen, Adresse und Bemerkungen sollen nicht bei Anteilscheinen und Rechnungen ausgeliefert werden (Datensparsamkeit).
- **`start_date` und `depot` ohne `null`**: Die Wunschliste nennt `| None`, die Modellfelder sind aber `NOT NULL`. Das Schema folgt dem Modell (immer gesetzt), das ist für Abnehmer einfacher. `creation_date` ist im Modell nullable und bleibt `date | None`.
- **`PartTypeOut.category: str`**: Name der Kategorie, `""` ohne Kategorie (analog `notes`; das Feld bleibt typstabil). Prefetch erweitert auf `parts__type__bundle__category`. Das Dashboard erkennt die Umwandlung am neuen Bestandteil der Kategorie «Gemüse» ohne «probe» im Typnamen.
- **Filter `part_type_name_contains` statt `has_probe_part`**: Die Wunschliste erlaubt beides. Der generische Textfilter (`parts__type__name__icontains`) kodiert die Namenskonvention «probe» nicht in der API und bleibt bei Umbenennungen nutzbar. `min_length=1`, da ein leerer Text alle Abos träfe. Umgesetzt als Unterabfrage (`pk IN (Bestandteile mit passendem Typ)`) statt Join, damit keine Duplikate entstehen und `count` und Seiten ohne `distinct()` stimmen.
- **`not_deactivated_before` / `not_paid_back_before`**: `deactivation_date IS NULL OR deactivation_date >= datum` (analog `payback_date`). `_filtered()` kennt heute nur gleichnamige Lookups; es nimmt neu zusätzlich `Q`-Objekte entgegen (aktiv, wenn der Parameter gesetzt ist). Die Filter zählen als Einschränkung für die `422`-Regel.
- **`until`** als `bill_date__lte`, Gegenstück zu `since`; beide schliessen den Stichtag ein. **`published`** als gleichnamiges Boolean-Feld.
- **Rückwärtskompatibilität**: nur zusätzliche Felder und optionale Parameter; Tests der bisherigen Felder bleiben gültig.

## Risks / Trade-offs

- [Adresse und Bemerkungen des Hauptbezügers, Name/E-Mail an Rechnungen sind personenbezogen] → Zugriff nur mit Bearer-Token, Zugriffsprotokoll und `no-store` bestehen; README hält den Hinweis fest.
- [Mehr Prefetches vergrössern Abfragen] → feste Zahl Abfragen unabhängig von der Listenlänge; `assertNumQueries`-Test wird auf die neuen Prefetches (`payments`, `member`, `bundle__category`, `depot`) angepasst.
- [Mehrere passende Bestandteile] → Unterabfrage statt Join; Test mit zwei passenden Bestandteilen prüft `count`.
- [Rundung von `open_amount`] → für CHF-Beträge ausreichend; `amount` bleibt ungerundet.
