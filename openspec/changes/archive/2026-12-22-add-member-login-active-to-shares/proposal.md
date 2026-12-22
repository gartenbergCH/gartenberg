# Proposal

## Why

Der Kündigungsprozess für Anteilscheine im Dashboard endet neu mit dem Schritt «Benutzerkonto deaktivieren» und soll selbst erkennen, dass das Login der Person gesperrt ist. Die API liefert diesen Status heute nicht. Benötigt bis 31. März 2027.

## What Changes

Rein additiv und schreibgeschützt: ein neues Feld, kein neuer Endpunkt, keine Migration.

- **Anteilschein** (`GET /api/shares/{id}` und `GET /api/shares`): `member` erhält `login_active` (Boolean, nie `null`). `true`, wenn weder das Benutzerkonto noch das Mitglied deaktiviert ist, sonst `false`.

### Abweichungen von der Anforderung

- **Herleitung erweitert:** Die Anforderung nennt nur `member.user.is_active`. juntagrico sperrt das Login aber auch über das Deaktivierungsdatum des Mitglieds (Hilfetext: «Sperrt Login und entfernt von E-Mail-Listen») und lässt `is_active` dabei auf `true`. Mit der wörtlichen Herleitung bliebe der Schritt nach der üblichen Deaktivierung in der Mitgliederverwaltung für immer offen. `login_active` berücksichtigt deshalb beide Wege.
- **«Mitglied ohne Benutzer» gibt es nicht:** Die Verknüpfung ist in juntagrico ein Pflichtfeld, und beim Anlegen eines Mitglieds entsteht das Benutzerkonto automatisch. Akzeptanzkriterium 3 ist gegenstandslos und wird nicht umgesetzt.
- **Nur Anteilscheine:** Rechnungen, Abos und Work-History erhalten das Feld nicht, obwohl die Anforderung es empfiehlt. Niemand braucht es dort, und `member` sieht schon heute je Endpunkt verschieden aus (IBAN und Adresse). Später additiv nachrüstbar.

Geprüft: Ein gleichwertiges Feld existiert in der API nicht.

Nicht Teil: Deaktivieren über die API, Benutzername, letzter Login, Berechtigungen, Datum oder Grund der Sperre, Filter nach Login-Status.

## Capabilities

### New Capabilities

### Modified Capabilities
- `api-share-data`: `member` im Anteilschein enthält zusätzlich `login_active`.

## Impact

- Code: `gartenberg/api.py`, `gartenberg/tests/test_api.py`, `README.md`.
- API: rückwärtskompatibel; die OpenAPI-Spezifikation wächst um das Feld.
- Dashboard: Feldname und Typ wie gewünscht, keine Anpassung nötig. Die Bedeutung von `false` umfasst zusätzlich das deaktivierte Mitglied.
- Datenschutz: ein zusätzliches Statusmerkmal, nur mit gültigem Token abrufbar.
- Keine neuen Abhängigkeiten.
