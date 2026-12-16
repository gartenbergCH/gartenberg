# Proposal

## Why

Das API-Zugriffsprotokoll zeigt, wer wann was aufgerufen hat und mit welchem Status, nicht aber, wie lange die Verarbeitung dauerte. Ohne Dauer lassen sich langsame Endpunkte (z. B. grosse Listen oder Batch-Abrufe mit `ids`) nicht erkennen, und Performance-Probleme des Dashboards sind nicht nachvollziehbar.

## What Changes

- Jeder protokollierte API-Aufruf erhält die Ausführungszeit in Millisekunden (Dauer der Verarbeitung im Server, von Eingang des Requests bis zur fertigen Antwort).
- Das Feld ist im Django-Admin in der Liste und im Detail sichtbar (nur lesend) und sortierbar.
- Bestehende Einträge ohne Dauer bleiben erhalten; ihr Wert ist leer.
- Keine Änderung an der API-Antwort selbst.

## Capabilities

### New Capabilities

### Modified Capabilities
- `api-access`: neue Anforderung, dass das Zugriffsprotokoll die Ausführungszeit je Aufruf festhält.

## Impact

- `gartenberg/models.py` (`ApiAccessLog`: neues Feld, `record()`), neue Migration `0009`.
- `gartenberg/api.py` (Zeitmessung im Decorator `log_access`).
- `gartenberg/admin.py` (`ApiAccessLogAdmin`).
- `gartenberg/tests/test_api.py` (`AccessLogTest`).
- Keine neuen Abhängigkeiten, keine API-Änderung für Clients.
