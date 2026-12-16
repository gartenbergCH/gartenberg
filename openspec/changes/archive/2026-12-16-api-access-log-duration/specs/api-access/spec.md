## ADDED Requirements

### Requirement: Zugriffsprotokoll hält die Ausführungszeit fest
Das Zugriffsprotokoll der API SHALL für jeden protokollierten Aufruf die Ausführungszeit in Millisekunden speichern, d. h. die Dauer der Verarbeitung im Server vom Eingang des Requests bis zur fertigen Antwort. Dies gilt auch für Aufrufe, die mit `401`, `404` oder `422` enden. Die Dauer MUST für Superuser im Admin einsehbar und nicht änderbar sein.

#### Scenario: Erfolgreicher Aufruf
- **WHEN** ein Daten-Endpunkt mit gültigem Token aufgerufen wird
- **THEN** enthält der Protokolleintrag eine Ausführungszeit von mindestens 0 ms

#### Scenario: Abgelehnter Aufruf
- **WHEN** ein Daten-Endpunkt ohne gültiges Token aufgerufen wird
- **THEN** enthält der Protokolleintrag mit Status `401` ebenfalls eine Ausführungszeit

#### Scenario: Bestehende Einträge
- **GIVEN** Protokolleinträge, die vor der Einführung der Ausführungszeit entstanden sind
- **WHEN** das Protokoll im Admin angezeigt wird
- **THEN** bleiben diese Einträge erhalten und zeigen keine Ausführungszeit an
