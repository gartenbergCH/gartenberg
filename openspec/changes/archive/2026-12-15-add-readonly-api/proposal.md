# Proposal

## Why

Externe Systeme (z. B. Buchhaltung, Auswertungen) müssen den Zustand einzelner Anteilscheine, Abos und Rechnungen abfragen können, ohne dass dafür ein Benutzerkonto mit Browser-Login nötig ist. Heute gibt es dafür nur die Weboberfläche und den CSV-Export.

## What Changes

- Neue, schreibgeschützte HTTP-API (JSON) unter `/api/`.
- Authentifizierung über ein festes Bearer-Token. Es wird beim Start der Anwendung automatisch erzeugt, falls noch keines existiert.
- Die OpenAPI-Spezifikation ist ohne Authentifizierung öffentlich abrufbar.
- Drei Abfragen per Id:
  - Anteilschein: Bezahlt am, Gekündigt am, Gekündigt auf, Zurückbezahlt am
  - Abo: Aktivierungsdatum, Kündigungsdatum, Deaktivierungsdatum
  - Rechnung: Bezahlt (ja/nein), Betrag
- Neue Abhängigkeit für API und OpenAPI-Erzeugung (siehe design.md).

## Capabilities

### New Capabilities
- `api-access`: Bearer-Token-Authentifizierung, automatische Token-Erzeugung beim Start, öffentliche OpenAPI-Spezifikation.
- `api-share-data`: Abruf der Datumsangaben eines Anteilscheins per Id.
- `api-subscription-data`: Abruf der Datumsangaben eines Abos per Id.
- `api-bill-data`: Abruf von Bezahlstatus und Betrag einer Rechnung per Id.

### Modified Capabilities

## Impact

- Code: neues Django-App-Modul bzw. Dateien in `gartenberg/` (API, Token-Modell + Migration, `urls.py`, `settings.py`), Admin-Anzeige des Tokens.
- Abhängigkeiten: `requirements.txt` (neues Paket, exakt gepinnt).
- Datenbank: eine neue Tabelle für das Token.
- Sicherheit: neue von aussen erreichbare Schnittstelle mit personenbezogenen Zusammenhängen (nur Ids und Daten, keine Namen); siehe Risiken im Design.
- Doku: README (Token, Endpunkte).
- Out of scope: schreibende Endpunkte, Auflistungen/Suche, mehrere Tokens oder Rollen, Rate-Limiting.
