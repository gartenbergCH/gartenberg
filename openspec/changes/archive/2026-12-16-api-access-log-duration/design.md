# Design

## Context

`ApiAccessLog` wird im Decorator `log_access` (`gartenberg/api.py`) geschrieben, der per `api.add_decorator(..., mode='view')` die ganze Django-View umschliesst (inkl. Authentifizierung und Validierung). `ApiAccessLog.record()` löscht zudem Einträge älter als 90 Tage. Siehe proposal.md für die Motivation.

## Goals / Non-Goals

**Goals:**
- Dauer je Aufruf erfassen, ohne Aufrufe zu verlangsamen oder Antworten zu gefährden.

**Non-Goals:**
- Keine Aggregation, Auswertung oder Alarmierung.
- Keine Messung von Middleware, Netzwerk oder Datenbankzeit einzeln.
- Keine Änderung an Aufbewahrung (90 Tage) oder API-Antworten.

## Decisions

- **Messpunkt im bestehenden Decorator `log_access`:** `time.perf_counter()` vor und nach dem Aufruf der View. Das umfasst Authentifizierung, Validierung, Query und Serialisierung der Antwort durch Ninja, aber nicht die Django-Middleware. Alternative Middleware: würde den Messpunkt auf alle Pfade ausweiten und die Trennung von der API aufweichen; für die Fragestellung (Dauer der API-Verarbeitung) unnötig. Die Zeit der Protokollierung selbst wird bewusst nicht mitgemessen (Messung endet vor `record()`).
- **Einheit ganze Millisekunden, `PositiveIntegerField(null=True, blank=True)`:** Genauigkeit reicht für die Fragestellung; `null` für bestehende Einträge, kein Backfill (der Wert ist nicht rekonstruierbar). Alternative `FloatField`/Mikrosekunden: unnötige Präzision.
- **`record(..., duration_ms=None)`:** neuer optionaler Parameter am Ende, bestehende Aufrufer bleiben gültig.
- **Fehlerverhalten unverändert:** Ausnahme beim Protokollieren wird weiter geloggt und verschluckt. Wirft die View selbst, wird wie bisher nichts protokolliert.
- **Admin:** `duration_ms` in `list_display` und `readonly_fields`; die Spalte ist dadurch sortierbar.

## Risks / Trade-offs

- Dauer enthält nicht die Middleware- und Netzwerkzeit → in der Admin-Beschriftung «Dauer (ms)» und in der Feldbeschreibung (`help_text`) als Verarbeitungsdauer der API-View ausweisen.
- Neue Migration auf kleiner Tabelle (max. 90 Tage Daten) → unkritisch; nullable Spalte ohne Default, rückwärts kompatibel für laufende Instanzen während des Deployments.
