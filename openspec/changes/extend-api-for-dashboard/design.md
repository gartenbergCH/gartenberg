# Design

## Context

`gartenberg/api.py` (django-ninja) liefert heute drei Einzel-Endpunkte mit flachen Schemas. Die Modelle: `Subscription` (`end_date`, `notes`, `primary_member`, `creation_date`, Bestandteile über `parts` → `SubscriptionPart` mit `type` → `SubscriptionType.name`), `Share` (`member`, `notes`, `cancelled_date`), `Bill` (`member`, `bill_date`, `paid`, `amount`; Rechnungen hängen am Mitglied, `related_name='bills'`). Jeder Aufruf wird bereits protokolliert und mit `no-store` ausgeliefert. Wunschliste: `API-WUENSCHE.md`.

## Goals / Non-Goals

**Goals:**
- Alle fünf Prioritäten der Wunschliste in einer rückwärtskompatiblen Erweiterung.
- Listen- und Einzelantworten teilen dieselben Schemas, damit die OpenAPI-Beschreibung konsistent bleibt.
- Feste Zahl von Datenbankabfragen pro Aufruf (kein N+1).

**Non-Goals:**
- Sortierung nach anderen Feldern, Schreibzugriffe, neue Authentifizierung.

## Decisions

- **Rechnungen am Abo = Rechnungen des Hauptbezügers (`primary_member`)**: Juntagrico kennt Rechnungen nur am Mitglied; der Hauptbezüger ist die abrechnende Person. Alternative alle Abo-Mitglieder – verworfen (Mitbezüger erhalten keine Abo-Rechnung, Fehlalarme beim «Zahlungseingang»). Das Dashboard filtert selbst nach Datum; zusätzlich steht `GET /api/bills?member_id=&since=` zur Verfügung.
- **Feldnamen**: Rechnungsdatum heisst in der API `date` (Wunsch), Quelle ist `Bill.bill_date`. `type` im Bestandteil ist ein Objekt `{id, name}` (stabile Id, wie gewünscht).
- **Bestandteile**: alle `parts` des Abos, unabhängig vom Zustand; Sortierung nach Aktivierungsdatum, dann Id.
- **Sammel-Endpunkte auf demselben Pfad** (`/subscriptions`, `/shares`, `/bills`) mit Query-Parametern; `ids` und Filter sind kombinierbar (UND). Ein Aufruf ohne jede Einschränkung ergibt `422`, damit nicht versehentlich der ganze Bestand (inkl. E-Mail-Adressen) fliesst. Alternative separate `/search`-Pfade – verworfen, die Wunschliste nennt die Sammel-Pfade.
- **Batch**: unbekannte Ids werden still ausgelassen (Dashboard vergleicht Ids selbst); das `404` der Einzel-Endpunkte bleibt. Obergrenze 100 Ids pro Aufruf begrenzt Antwortgrösse und Query-Länge. Der Batch-Abruf ist zusätzlich paginiert wie die Filterlisten.
- **Paginierung**: `ninja.pagination.LimitOffsetPagination` (`@paginate`) mit Standard `limit` 100 und Maximum 500; die Antwort ist `{items, count}`, `count` = Gesamtzahl. So ist Unvollständigkeit erkennbar, ohne dass die Antwort unbegrenzt wächst. Alternative Cursor-Paginierung – verworfen (unnötig komplex). Alternative Header `X-Total-Count` – verworfen, `count` im Body ist für das Dashboard einfacher. Da die Listen neu sind, entsteht keine Inkompatibilität.
- **Filter-Semantik**: `*_since` heisst `>=`. `created_since` stützt sich auf `Subscription.creation_date`. `since` bei Rechnungen auf `bill_date`.
- **Performance**: `select_related('primary_member')`, `prefetch_related('parts__type')` und für Rechnungen ein `Prefetch` auf `primary_member__bills` bzw. `select_related('member')` bei Anteilscheinen. Test mit `assertNumQueries` für die Liste.
- **Schemas**: gemeinsame `MemberOut`, `PartOut`, `BillOut` (mit `date`, `member_id`); `SubscriptionOut.bills` nutzt `BillOut` ohne eigenes Zusatzschema. Die ausgelieferte `BillOut` im Abo enthält damit auch `member_id`; das ist harmlos und hält ein Schema.
- **ids-Parsing**: als kommagetrennter String-Parameter, im Handler in Ints gewandelt; Fehler als `422` (ninja `HttpError`/Validierung).

## Risks / Trade-offs

- [Personenbezogene Daten (Name, E-Mail) neu über die API] → Zugriff nur mit Bearer-Token, Zugriffsprotokoll und `no-store` bestehen; README und Proposal halten es fest. Das Token bleibt die einzige Schranke; bei Verdacht Token rotieren (Datensatz löschen, `migrate`).
- [Notizen können Freitext mit Sensiblem enthalten] → vom Dashboard ausdrücklich gewünscht; unverändert durchgereicht.
- [Grosse Filterlisten] → Filterpflicht, Paginierung (max. 500 pro Seite) und 100er-Grenze bei `ids`.
- [Paginierung bei sich ändernden Daten] → bei Offset-Paginierung können Einträge zwischen zwei Seiten verschoben werden; stabile Sortierung nach `id` begrenzt das Risiko.
- [`Subscription.bills` vergrössert die Einzelantwort] → ein Prefetch, keine zusätzliche Abfrage pro Rechnung.
- [Hauptbezüger wechselt] → Rechnungen folgen dem aktuellen Hauptbezüger, nicht der Historie; für «Zahlungseingang prüfen» akzeptiert.
