# Design

## Context

`/manage/share` läuft bereits über `ActiveSharesView` (`gartenberg/views.py`) und das Template-Override `manage/share/show.html`, beide für die Spalte «Ausgeliehen». Das juntagrico-Template setzt den Block `inner_list_head`, `inner_list_foot` und `inner_list_entry` direkt nach «Kontakt» an und beginnt ihn mit «Bestellt am».

juntagrico führt Mitgliedschaften im Modell `Membership` (`account`, `activation_date`, `deactivation_date`). Eine Person kann mehrere haben, aber nur eine gleichzeitig aktive; das stellt juntagrico beim Speichern sicher. Nicht zu verwechseln mit `SubscriptionMembership`, der Zugehörigkeit zu einem Abo.

## Goals / Non-Goals

**Goals:** Keine zusätzliche Abfrage pro Zeile; Berechnung ohne Datenbank testbar.

**Non-Goals:** Kalendergenaue Berechnung in Jahren, Monaten und Tagen.

## Decisions

- **Startdatum per Subquery:** `ActiveSharesView.get_queryset()` ergänzt die Abfrage um `membership_since`, das `activation_date` aus `Membership.objects.active()` zum `member` des Anteilscheins. Das nutzt juntagricos eigene Definition von «aktiv» und bleibt bei einer Abfrage. Alternativen:
  - `prefetch_related` auf `member__memberships`: lädt alle Mitgliedschaften, und das Template müsste die aktive suchen.
  - Join über `member__memberships`: verdoppelt Zeilen bei Personen mit mehreren Mitgliedschaften.
- **Nur in `ActiveSharesView`, nicht im `ShareLoanListMixin`:** Das Mixin gilt auch für die gekündigten Anteilscheine, die die Spalte nicht erhalten. Der Docstring des Abschnitts wird angepasst.
- **Berechnung in einem Template-Filter `years_since`** in `gartenberg/templatetags/gartenberg/membership.py`: Tage bis `datetime.date.today()` geteilt durch 365.25, formatiert mit einer Nachkommastelle, leerer Text ohne Datum. Damit ergibt jeder Jahrestag nach dem Runden genau `n.0`. Alternative: in SQL rechnen. Verworfen, weil Datumsdifferenzen in SQLite (Tests) und Postgres (Produktion) verschieden sind.
- **Python-Formatierung statt `floatformat`:** Die Sprache ist `de`, `floatformat` schriebe `4,8`. Der Dezimalpunkt ist verlangt, und nur damit erkennt DataTables die Spalte ohne weitere Konfiguration als Zahl.
- **Position:** In den drei Blöcken steht die neue Zelle vor `{{ block.super }}`, «Ausgeliehen» bleibt danach. Die Kopfzelle erhält die Klasse `filter`; Filterfeld und Sortierung liefert das vorhandene Tabellen-Skript. Die anderen Listen erben das Template, ersetzen aber diese Blöcke ohne `block.super` und bleiben unverändert.

## Risks / Trade-offs

- [Der Wert weicht innerhalb eines Jahres um höchstens etwa einen Tag von einer kalendergenauen Rechnung ab] → Bei einer Nachkommastelle (rund 36 Tage) unerheblich.
- [Leere Zellen könnten verhindern, dass DataTables die Spalte als Zahl erkennt] → Der E2E-Test sortiert mit einem Wert ab 10 und, falls in den Testdaten vorhanden, mit leeren Zellen.
- [Fehlt eine Mitgliedschaft oder ist ihr Datum falsch, stimmt die Anzeige nicht] → Die leere Zelle macht fehlende sichtbar; korrigiert wird im Admin an der Mitgliedschaft.
- [juntagrico ändert Blöcke oder Spaltenreihenfolge] → Ein Test prüft die Nachbarspalten und schlägt beim Update an.
