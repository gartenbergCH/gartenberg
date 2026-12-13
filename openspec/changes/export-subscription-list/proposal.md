# Proposal

## Why

Auf `/manage/subscription` ("Alle aktiven Abos im Überblick", aktuell 129 Abos) lässt sich die Tabelle nur ansehen und filtern, aber nicht exportieren. Für Auswertungen und Weiterverarbeitung ausserhalb von juntagrico (Excel) muss die Liste heute von Hand abgetippt oder kopiert werden.

## What Changes

- Neuer Export der aktiven Abos als CSV-Datei, abrufbar über einen Button auf `/manage/subscription`.
- Spalten: `AboId`, `Deptname`, `Aktivierungsdatum`, `Vorname`, `Nachname`, `Inhalt`.
- Eine Zeile pro aktivem Abo, mit dem Hauptbezüger; weitere Mitglieder des Abos werden nicht exportiert. Die Zeilenzahl entspricht damit der Zahl der aktiven Abos (aktuell 129).
- Dieselben Berechtigungen wie die Seite selbst.

## Capabilities

### New Capabilities
- `subscription-list-export`: CSV-Export der aktiven Abos aus der Verwaltungsübersicht (Spalten, Zeilenlogik, Dateiformat, Berechtigung).

### Modified Capabilities

## Impact

- `gartenberg/views.py`, `gartenberg/urls.py`: neue View und Route vor dem juntagrico-Catch-all.
- `gartenberg/templates/juntagrico/manage/subscription/show.html`: Override, der den Export-Button ergänzt.
- Tests (Django, E2E) und `docs/e2e-testcases.md`.
- Keine neuen Abhängigkeiten, keine Migration, keine Änderung an juntagrico-Paketen.

## Annahmen (ohne Rückfrage getroffen, bitte prüfen)

- **CSV statt .xlsx**: Excel öffnet CSV (UTF-8 mit BOM, Semikolon) direkt; keine neue Abhängigkeit nötig.
- Ein Abo ohne Hauptbezüger erscheint trotzdem, mit leeren Namensfeldern.
- **`Deptname`** ist der Depotname; **`Inhalt`** entspricht der Spalte "Inhalt" der Tabelle (mehrere Bestandteile mit "; " verbunden).
- Exportiert wird immer die vollständige Liste der aktiven Abos, nicht der aktuelle Tabellenfilter im Browser.
