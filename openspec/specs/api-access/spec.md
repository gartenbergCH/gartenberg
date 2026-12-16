# api-access Specification

## Purpose

Externe Systeme greifen mit einem festen Bearer-Token auf die schreibgeschützte API zu; die OpenAPI-Spezifikation ist öffentlich abrufbar.

## Requirements

### Requirement: Bearer-Token schützt die Daten-Endpunkte
Alle Daten-Endpunkte unter `/api/` MUST ein gültiges Bearer-Token im Header `Authorization: Bearer <token>` verlangen. Ohne oder mit falschem Token SHALL die Antwort `401` lauten und keine Daten enthalten.

#### Scenario: Kein Token
- **WHEN** ein Daten-Endpunkt ohne `Authorization`-Header aufgerufen wird
- **THEN** antwortet die API mit `401`

#### Scenario: Falsches Token
- **WHEN** ein Daten-Endpunkt mit einem unbekannten Token aufgerufen wird
- **THEN** antwortet die API mit `401`

#### Scenario: Gültiges Token
- **WHEN** ein Daten-Endpunkt mit dem gültigen Token aufgerufen wird
- **THEN** wird die Anfrage verarbeitet

### Requirement: Festes Token wird beim Start erzeugt
Beim Start der Anwendung SHALL ein zufälliges, ausreichend langes Token erzeugt und gespeichert werden, sofern noch keines existiert. Ein vorhandenes Token MUST unverändert bleiben (auch über Neustarts und Deployments hinweg). Das Token MUST für Administrierende mit Superuser-Recht einsehbar sein, ohne dass es in Logs ausgegeben wird.

#### Scenario: Erster Start
- **GIVEN** es existiert noch kein Token
- **WHEN** die Anwendung startet
- **THEN** ist danach genau ein Token gespeichert

#### Scenario: Neustart
- **GIVEN** ein Token existiert
- **WHEN** die Anwendung erneut startet
- **THEN** bleibt das Token unverändert und es wird kein zweites erzeugt

### Requirement: OpenAPI-Spezifikation ist öffentlich
Die OpenAPI-Spezifikation (JSON) der API SHALL ohne Authentifizierung abrufbar sein und alle Daten-Endpunkte samt Antwortschemas, Fehlerantworten und dem Bearer-Sicherheitsschema beschreiben.

#### Scenario: Abruf ohne Token
- **WHEN** die OpenAPI-Spezifikation ohne `Authorization`-Header abgerufen wird
- **THEN** antwortet die API mit `200` und einem gültigen OpenAPI-Dokument
- **AND** das Dokument beschreibt die Endpunkte für Anteilscheine, Abos und Rechnungen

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
