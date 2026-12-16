# Tasks

## 1. Modell und Migration

- [x] 1.1 `ApiAccessLog.duration_ms` (`PositiveIntegerField`, null/blank, `verbose_name` «Dauer (ms)», `help_text`) und `record(..., duration_ms=None)` ergänzen; Migration `0009` erzeugen mit `tooling/docker.sh manage makemigrations` und prüfen, dass `manage makemigrations --check` keine weiteren Änderungen meldet
- [x] 1.2 Test in `AccessLogTest`: `record()` ohne Dauer speichert `None`, mit Dauer den Wert; `tooling/docker.sh test` ist grün

## 2. Messung in der API

- [x] 2.1 In `log_access` (`gartenberg/api.py`) die Dauer mit `time.perf_counter()` messen (vor dem View-Aufruf bis vor `record()`) und als ganze Millisekunden übergeben
- [x] 2.2 Tests in `AccessLogTest`: Einträge für 200, 401 und 422 haben `duration_ms >= 0`; mit gepatchtem `perf_counter` wird ein erwarteter Wert gespeichert; `tooling/docker.sh test` ist grün

## 3. Admin

- [x] 3.1 `duration_ms` in `list_display` und `readonly_fields` von `ApiAccessLogAdmin` aufnehmen; Test oder manuelle Prüfung via `tooling/docker.sh demo`, dass die Liste und das Detail die Spalte zeigen und alte Einträge leer bleiben
- [x] 3.2 `tooling/docker.sh lint` ist ohne Befunde; falls die Zugriffsprotokoll-Felder in README/docs beschrieben sind, dort die Dauer ergänzen
