# Design

## Context

Motivation siehe proposal.md. Heute mailt `report_unpaid_bills` in `gartenberg/reports/payments.py` als wöchentliche Aufgabe `unpaid-bills` an `receive_unpaid_bills`. Rhythmus, Empfänger und Protokoll liefern `weekly_job` und `mail_to_permission`.

Die drei Seiten von juntagrico-billing 2.1.1 fragen so ab:

| Seite | Abfrage |
| --- | --- |
| `jb:pending-bills-list` | `group_billables_by_member(get_billable_items(year))`, je gewähltes Geschäftsjahr |
| `jb:unpublished-bills-list` | `get_unpublished_bills()` |
| `jb:bills-notify` | `Bill.objects.filter(notification_sent=False)`, auch unveröffentlichte |

Alle drei verlangen `juntagrico.is_book_keeper`. Das Geschäftsjahr der ersten steht in der Session und lässt sich nicht verlinken.

## Goals / Non-Goals

**Goals:** Gleiche Zählung wie die Seiten, auf denen die Arbeit erledigt wird. Keine Änderung an Registry, Runner oder Versand.

**Non-Goals:** Beträge der anstehenden Rechnungen, Vorschau, eigene Seite.

## Decisions

**Funktionen von juntagrico-billing verwenden** (`get_billable_items`, `group_billables_by_member`, `get_unpublished_bills` aus `juntagrico_billing.util.billing`) statt eigener Abfragen. Was als verrechnet gilt, steht so an einer Stelle, und die Mail weicht auch nach einem Update nicht von der Seite ab. Eine eigene Abfrage wäre schneller, müsste aber Zuschläge und Zeiträume nachbilden.

**Nicht angekündigt** ist `Bill.objects.published().filter(notification_sent=False)`, also enger als die Seite; Begründung im Proposal.

**Neues Modul `gartenberg/reports/bills.py`** mit `pending_bills()` (Liste aus Geschäftsjahr und Mitgliedern, nach `start_date`, ohne leere), `unannounced_bills()`, dem verschobenen `unpaid_bills()` und `report_bills(log)`. `payments.py` behält nur die Anteilscheine und heisst danach `shares.py`. `UNPAID_DAYS` und die Berechnung des Stichtags brauchen beide; sie kommen nach `gartenberg/reports/__init__.py`. Verworfen: alles in `payments.py` lassen, der Name passte nicht mehr.

**Anzahl und Link statt einzelner Einträge** für die drei neuen Punkte. Nach einem Rechnungslauf sind es über hundert, und erledigt werden sie gesammelt auf der verlinkten Seite. Unbezahlte bleiben einzeln, weil man ihnen einzeln nachgeht.

**Betreff und Ergebnis aus denselben Zählern,** etwa «Rechnungen: 78 anstehend, 3 unveröffentlicht, 2 unbezahlt», ohne Punkte mit 0. Anstehend ist die Summe über die Geschäftsjahre. Ohne Fall lautet das Ergebnis «Keine offenen Punkte bei den Rechnungen.»

**Ablauf:** je Geschäftsjahr eine Zeile mit den Ids der Mitglieder, je eine Zeile mit den Ids der unveröffentlichten und der nicht angekündigten Rechnungen, unbezahlte wie bisher je eine Zeile. `log` speichert jede Zeile einzeln; eine Zeile pro Fall ergäbe nach einem Rechnungslauf hunderte Schreibzugriffe.

**Technische Namen bleiben, Bezeichnungen ändern.** Die Aufgabe heisst weiter `unpaid-bills`, die Berechtigung `receive_unpaid_bills`. Am Namen der Aufgabe hängen das bisherige Protokoll und die Wochensperre: Umbenannt liefe sie in der Woche des Deployments ein zweites Mal. Neu lauten die Bezeichnungen «Offene Punkte bei Rechnungen melden» und «Meldung zu Rechnungen erhalten». Ein Kommentar in `scheduled.py` hält den Grund fest.

**Migration `0029`** mit `AlterModelOptions` und `RunPython`. Django legt nach `migrate` nur fehlende Berechtigungen an und ändert den Namen bestehender nicht; ohne `RunPython` bliebe in der Produktion die alte Bezeichnung. Die Zeile wird per `filter(...).update(name=...)` geändert, die Zuweisungen bleiben daran hängen. Auf einer leeren Datenbank gibt es sie noch nicht, dann ändert der Schritt nichts. Der Rückweg setzt den alten Namen.

## Risks / Trade-offs

- [Die Altlasten (2024: 37, 2025: 40 Mitglieder) stehen jede Woche in der Mail und können neue Fälle überdecken] → So entschieden. Die Anzahl je Geschäftsjahr macht neue Fälle im laufenden Jahr trotzdem sichtbar. Weg sind sie erst, wenn die Rechnungen erstellt sind.
- [«Rechnungen generieren» erstellt alle anstehenden eines Geschäftsjahrs auf einmal, auch jene über CHF 0] → Verhalten von juntagrico-billing, unverändert.
- [`get_billable_items` lädt je Rechnungsposition und Bestandteil einzeln nach, einige hundert Abfragen pro Geschäftsjahr] → Läuft einmal pro Woche im Hintergrund, bei drei Geschäftsjahren unkritisch.
- [Funktionen aus `util` sind keine zugesicherte Schnittstelle] → Die Version ist gepinnt, und ein Test vergleicht die Anzahl mit der Seite; ein Update mit Änderungen fällt in der Pipeline auf.
- [Nach dem Anlegen eines neuen Geschäftsjahrs stehen sofort alle Mitglieder mit Abo an] → Gewollt: Genau dann sind die Rechnungen zu erstellen.

## Migration Plan

Deployen samt `migrate`. Die neue Fassung kommt am nächsten Montag, früher über «Jetzt ausführen» unter «Aufgabenläufe». Zurück: Migration auf `0028` zurücksetzen und die vorherige Version deployen; ohne das Zurücksetzen bleibt nur die neue Bezeichnung stehen, ohne Folgen.
