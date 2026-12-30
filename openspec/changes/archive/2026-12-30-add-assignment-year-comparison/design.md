# Design

## Context

Motivation siehe proposal.md. Vorlage ist im Repository `gartenberg-dashboard` der Use Case UC-003 mit `ArbeitseinsatzJahresvergleichAnzeigen` und `JdbcArbeitseinsatzRepository.monatsStatistik`.

Befunde aus juntagrico und dem lokalen Produktionsdump vom 28.12.2026:

- `Job.slots` zählt Plätze, `Assignment.amount` ist ein Wert (Standard: Multiplikator des Jobs). «Belegt» kann deshalb theoretisch über «Ausgeschrieben» liegen; vier Jobs haben einen Multiplikator ungleich 1.
- Vier Jobs seit 2023 haben unendlich viele Plätze (`infinite_slots`).
- Einsätze sind ab 2022 erfasst, rund 440 bis 540 Jobs pro Jahr. Für 2027 sind bereits 196 Jobs ausgeschrieben.
- Zwei Jobs liegen in Schweizer Zeit in einem anderen Monat als in UTC.
- Den Menü-Override `juntagrico/menu/admin/assignments.html` gibt es bereits für «Nachholen».

## Goals / Non-Goals

**Goals:** Gleiche Zahlen wie im Dashboard, wenige Abfragen unabhängig von der Datenmenge.

**Non-Goals:** Gemeinsame Abstraktion mit den Kennzahlen, Zwischenspeichern.

## Decisions

**Eigenes Modul `gartenberg/year_comparison.py`** mit Abfrage und View, ein Modul pro Thema wie `catch_up.py`. Das Paket `key_figures` passt nicht: Es verlangt eine andere Berechtigung und rechnet auf vollständig geladenen Tabellen zu Stichtagen.

**Zwei gruppierte Abfragen, je eine für Plätze und Werte.** `Job` und `Assignment` mit `canceled=False`, nach `ExtractYear` und `ExtractMonth` von `time` bzw. `job__time` gruppiert, beide Jahre zusammen. Ein Join von Jobs und Zuweisungen in einer Abfrage würde die Plätze je Zuweisung vervielfachen; das Dashboard umgeht das mit einer Unterabfrage. Mit leerem `order_by()`, damit keine Standardsortierung die Gruppierung aufteilt.

**Schweizer Zeit über Django.** `USE_TZ` ist aktiv und `TIME_ZONE` ist `Europe/Zurich`; `ExtractYear` und `ExtractMonth` rechnen in der aktiven Zeitzone, und gefiltert wird auf dem so berechneten Jahr. Das gilt für SQLite und Postgres und hängt nicht von der Zeitzone der Datenbanksitzung ab wie `time::date` im Dashboard.

**Laufendes Total in Python** beim Aufbau der zwölf Monate je Jahr. Fensterfunktionen brächten nichts, weil Monate ohne Einsatz ohnehin ergänzt werden. Ob ein Monat Einsätze hat, entscheidet das Vorhandensein einer Zeile der Job-Abfrage, nicht die Summe: Ein Job mit unendlich vielen Plätzen kann 0 Plätze haben.

**Unendliche Plätze** zählen mit der erfassten Platzzahl, wie im Dashboard. Ihre Anmeldungen zu schätzen oder sie auszuschliessen, würde bei vier Jobs wenig ändern und die Zahlen vom Dashboard abweichen lassen.

**Kalenderjahr statt juntagricos Geschäftsjahr.** Die Tabelle läuft von Januar bis Dezember, und die Kennzahlen rechnen ebenfalls so. Das laufende Jahr kommt aus `timezone.localdate()`.

**Sechs feste Jahre** wie im Dashboard statt «ab dem ersten Jahr mit Daten» wie bei «Nachholen». Die Auswahl bleibt damit begrenzt und braucht keine Abfrage. Ende 2026 ist 2021 noch leer, ab 2027 haben alle angebotenen Jahre Daten.

**View und Route:** `YearComparisonView` mit `MultiplePermissionsRequiredMixin` und `TemplateView`, Berechtigung wie `CatchUpView`. Pfad `manage/assignments/year-comparison`, Name `manage-assignments-year-comparison`, vor dem juntagrico-Include. Weil der Name `manage-assignments` enthält, klappt das Untermenü von selbst auf. Parameter `year1` und `year2` per GET, damit ein Vergleich verlinkbar ist. Geprüft wird durch Vergleich mit den angebotenen Jahren als Text, wie in `CatchUpView`; dadurch gelangt kein beliebiger Wert in eine Datumsrechnung.

**Template** erweitert `base.html`, nicht `juntagrico/manage/base.html`: Suche und Sortierung ergeben bei zwölf festen Monaten mit laufendem Total keinen Sinn. Monatsnamen über den Django-Datumsfilter, Zahlen mit `floatformat:-2` wie bei «Nachholen», rechtsbündig in `table-responsive`. Der Hinweis unter der Tabelle erklärt, dass «Belegt» die Werte der Zuweisungen summiert und bevorstehende Einsätze mitzählen.

## Risks / Trade-offs

- [«Belegt» wird als Anzahl Personen gelesen] → Hinweis unter der Tabelle.
- [Vergleich mit dem laufenden Jahr wirkt tief, weil Anmeldungen noch kommen] → Hinweis nennt bevorstehende Einsätze; das laufende Total erlaubt den Vergleich bis zu einem Monat.
- [Funktion besteht vorübergehend doppelt] → Zahlen vor dem Entfernen im Dashboard mit dem Produktionsstand abgleichen (Aufgabe 3.2).

## Migration Plan

Keine Migration. Rückbau durch Zurücksetzen des Codes.
