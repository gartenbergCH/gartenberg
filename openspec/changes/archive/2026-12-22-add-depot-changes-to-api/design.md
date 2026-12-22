# Design

## Context

Siehe proposal.md. Das Depot eines Abos ändert sich in juntagrico auf drei Wegen:

| Weg | Code | Signal von juntagrico |
|---|---|---|
| Mitglied | `views_subscription.depot_change`: `future_depot`, bei wartendem Abo direkt `depot` | `depot_changed`, **vor** `save()` |
| Bestätigung (Liste oder `generate_depot_list --future`) | `Subscription.activate_future_depot` | `depot_change_confirmed`, ohne altes Depot |
| Admin-Formular | `SubscriptionAdmin`, Felder `depot` und `future_depot` | keines |

Alle drei rufen `Subscription.save()` auf. In juntagrico, -billing und -assignment-request gibt es kein `QuerySet.update()` auf diesen Feldern.

## Goals / Non-Goals

**Goals:**
- Alle drei Wege mit einem Mechanismus erfassen, ohne die Pakete zu ändern.
- Stabile `id` je Änderung, damit ein Aufrufer erkennt, was er schon verarbeitet hat.

**Non-Goals:**
- Kein allgemeines Änderungsprotokoll für Abos.
- Kein Merken des Verarbeitungsstands pro Aufrufer; das ist dessen Sache.

## Decisions

- **`pre_save`/`post_save` auf `Subscription` statt der juntagrico-Signale.** Dem Admin-Weg fehlt ein Signal, und gerade er ist laut Admin-Protokoll verbreitet. `pre_save` liest die Depots des Abos aus der Datenbank und legt sie an der Instanz ab, `post_save` liest sie erneut, vergleicht und schreibt. Verglichen wird der Stand der Datenbank, nicht jener der Instanz: Eine doppelte Bestätigung ergibt so keinen zweiten Eintrag (gleichzeitige siehe Regel 1), und `save(update_fields=…)` braucht keine Sonderbehandlung. `raw=True` (Fixtures) wird übersprungen. Verworfen: Datenbank-Trigger (Tests laufen auf SQLite, Produktion auf Postgres) und `django-simple-history` (neue Abhängigkeit, ganze Kopien des Abos).

- **Ein Datensatz pro Änderung (`DepotChange`), nicht pro Ereignis.** Felder: `subscription` (CASCADE), `old_depot`/`new_depot` (SET_NULL, `related_name='+'`), `old_depot_name`/`new_depot_name`, `requested_at`, `applied_at`, `withdrawn_at` (alle nullbar). Der Status wird aus den Zeitpunkten abgeleitet, nicht gespeichert, damit sich beide nicht widersprechen können. Ein Ereignisprotokoll würde den Aufrufer zwingen, Meldung und Anwendung selbst zusammenzuführen.

- **Regeln in `post_save`** (d = Depot, f = zukünftiges Depot; `f == d` gilt als «kein f»), in dieser Reihenfolge:
  1. Führt die offene Änderung nach d, wird sie angewendet (`applied_at`; hat d geändert, `old_depot` = bisheriges d). Das gilt auch, wenn d in diesem Speichern nicht geändert hat, und holt so eine nicht aufgezeichnete Anwendung nach. Hat d geändert, ohne dass eine offene Änderung dorthin führte, entsteht ein angewendeter Eintrag ohne `requested_at`, ausser ein gleichzeitiger Aufruf hat seit dem Lesen in `pre_save` denselben Wechsel schon aufgezeichnet.
  2. Eine noch offene Änderung, deren Ziel nicht mehr f ist, wird zurückgezogen. Ist das Ziel noch f und d hat geändert, wird ihr `old_depot` auf das neue d nachgeführt.
  3. Ist f gesetzt und keine Änderung offen, entsteht eine offene.

  Bei einem neuen Abo gilt nur Regel 3. Regel 3 fragt nach einer offenen Änderung statt nach «f geändert»; eine wegen eines Fehlers verpasste Meldung wird so beim nächsten Speichern nachgeholt.

- **Depotname als Kopie, Fremdschlüssel mit SET_NULL.** PROTECT würde das Löschen alter Depots neu verhindern, CASCADE die Historie löschen. Solange das Depot existiert, liefert die API den aktuellen Namen, wie überall sonst.

- **Fehler blockieren nicht.** Das Schreiben läuft in `transaction.atomic()` (Savepoint, damit ein DB-Fehler eine umgebende Transaktion auf Postgres nicht unbrauchbar macht); Ausnahmen gehen an `logger.exception`, wie beim Mail- und API-Protokoll. Auch das Lesen in `pre_save` ist so abgesichert. Das Abo ist bei `post_save` bereits geschrieben, ein Abbruch ergäbe nur eine irreführende Fehlerseite.

- **Eigener Endpunkt statt Feld oder Filter an `/subscriptions`.** Ein Abo kann mehrere Änderungen haben, und jede braucht eine eigene `id` für den Prozessstart. Umsetzung mit den vorhandenen Helfern (`_filtered`, `BoundedLimitOffsetPagination`, `LIST_ERRORS`), `select_related` auf beide Depots. `status` ist ein `Literal`, ungültige Werte ergeben damit 422. Mitgliedsdaten sind nicht enthalten; der Aufrufer holt sie mit `/api/subscriptions?ids=…`.

- **`changed_since` statt je eines Filters pro Zeitpunkt.** Ein Abruf liefert alles Neue; ob ein Prozess bei der Meldung oder erst bei der Anwendung startet, entscheidet der Aufrufer anhand von `status`. Die Auflösung ist ein Tag wie bei den übrigen Filtern: Der Aufrufer fragt mit Überlappung ab und erkennt Bekanntes an `id` und `status`.

- **Keine Ansicht im Admin.** Ein registrierter Admin ohne Löschrecht würde das Löschen eines Abos im Admin blockieren, weil Django die Rechte der mitgelöschten Objekte prüft. Niemand hat die Ansicht verlangt.

- **Unbegrenzte Aufbewahrung.** Es fallen wenige Einträge pro Jahr an, und sie sind der einzige Nachweis. Mit dem Abo verschwinden sie.

## Risks / Trade-offs

- [Änderungen per SQL-Konsole oder `QuerySet.update()` lösen keine Signale aus] → in README festhalten; die SQL-Konsole ist standardmässig deaktiviert. Ein so gesetztes `future_depot` holt Regel 3 beim nächsten Speichern nach.
- [Ein Fehler beim Aufzeichnen bleibt für den Aufrufer unsichtbar] → steht im Anwendungsprotokoll (Logger `gartenberg` in `LOGGING`). Meldung und Anwendung einer gemeldeten Änderung werden beim nächsten Speichern des Abos nachgeholt, mit dann aktuellem Zeitpunkt; eine verpasste direkte Änderung bleibt verloren.
- [Eine Korrektur im Admin (Tippfehler, sofort rückgängig) erscheint als zwei angewendete Änderungen] → sachlich richtig; der Aufrufer sieht beide mit Zeitpunkt.
- [Einige zusätzliche Abfragen pro Speichern eines Abos] → vernachlässigbar.
- [Aufrufer verpasst eine Änderung, die zwischen zwei Abrufen gemeldet und angewendet wurde, wenn er nur `status=pending` abfragt] → README empfiehlt `changed_since`.

## Migration Plan

1. Schema-Migration `0013` und Datenmigration `0014`, die für Abos mit `future_depot` ungleich `depot` je einen offenen Eintrag ohne `requested_at` anlegt. Läuft beim Containerstart. Im lokalen Dump betrifft das keines der 241 Abos.
2. Rollback: Rückwärtsmigration entfernt die Tabelle und damit die bis dahin aufgezeichnete Historie; an den Daten von juntagrico ändert sich nichts.
