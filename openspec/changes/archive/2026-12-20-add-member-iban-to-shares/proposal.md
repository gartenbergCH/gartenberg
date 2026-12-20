# Proposal

## Why

Das Dashboard erzeugt in der Prozessübersicht eine Auszahlungsliste der Anteilscheine (Excel) und braucht dafür pro Anteilschein die IBAN des Mitglieds. Das Dashboard soll die Kopie der Betriebsdatenbank künftig nicht mehr lesen; die IBAN (`juntagrico_member.iban`) liefert die API heute nicht. Die Anforderung des Abnehmers (`API-ANFORDERUNG-IBAN.md`) wird hier umgesetzt und danach entfernt.

## What Changes

Rein additiv und schreibgeschützt: ein neues Feld, kein neuer Endpunkt, keine Migration.

- **Anteilschein** (`GET /api/shares/{id}` und `GET /api/shares`): das Objekt `member` erhält zusätzlich `iban` (String, unverändert wie in juntagrico erfasst; `""`, wenn keine erfasst ist).

### Abweichungen von der Anforderung

- **Nur Anteilscheine:** `iban` erscheint nicht in Rechnungen, im Hauptbezüger der Abos und in `work-history`, obwohl die Anforderung das als «sollte» nennt. Zwingend ist nur `shares`; die IBAN wird dort ausgegeben, wo sie gebraucht wird (Datensparsamkeit). Nachrüsten ist jederzeit additiv möglich. Entscheid des Auftraggebers dieser Change.
- **`GET members/{id}` existiert nicht** in dieser API; es gibt nur `GET /api/members/{id}/work-history`, das Mitglieder bewusst nur mit `id` und Namen zeigt.
- **`""` statt `null`:** Das Feld ist in juntagrico ein Pflichtstring mit Standard `""`. Die API gibt es unverändert als `""` aus; die Anforderung lässt `null` oder leer zu, das Dashboard behandelt beides als leere IBAN. Der Schlüssel heisst wie gewünscht `iban`.
- **Berechtigung:** Es gibt genau ein Bearer-Token für alle Endpunkte. Ein eigener Berechtigungsumfang für die IBAN würde ein zweites Token und ein Scope-Modell erfordern und steht in keinem Verhältnis zum Nutzen. Empfehlung: bestehendes Token, Datenschutzhinweis im README (Token, Protokoll und `no-store` bestehen bereits).

Nicht Teil: Validierung oder Normalisierung der IBAN (Ausgabe 1:1), IBAN in anderen Endpunkten, Scope-Modell, schreibende Zugriffe.

## Capabilities

### New Capabilities

### Modified Capabilities
- `api-share-data`: `member` im Anteilschein enthält zusätzlich `iban`.

## Impact

- Code: `gartenberg/api.py` (neues Schema für das Mitglied mit IBAN, nur in `ShareOut`), `gartenberg/tests/test_api.py`, README.
- API: rückwärtskompatibel (neues Feld); OpenAPI-Spezifikation wächst automatisch.
- Datenschutz: Die IBAN ist ein Personendatum und wird erstmals über die API ausgegeben, nur für Aufrufe mit gültigem Token. Zugriffsprotokoll enthält keine Antwortinhalte, Antworten tragen `Cache-Control: no-store`.
- Keine neuen Abhängigkeiten, keine Migrationen. Der Abnehmer läuft schon vorher (fehlendes Feld = leere IBAN).
