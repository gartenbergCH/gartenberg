# Proposal

## Why

Wer die Liste «Aktive Anteilscheine» durchgeht, sieht heute nicht, wie lange jemand schon Mitglied ist. Diese Angabe muss man pro Person im Admin nachschlagen und selbst ausrechnen.

## What Changes

- **Liste «Aktive Anteilscheine»** (`/manage/share`): neue Spalte «Mitgliedschaftsjahre» zwischen «Kontakt» und «Bestellt am». Sie zeigt die Dauer der Mitgliedschaft bis heute als Zahl mit einer Nachkommastelle und Dezimalpunkt, zum Beispiel `4.8`. Sortierbar und filterbar wie die übrigen Spalten.

### Annahmen

- Massgebend ist das Aktivierungsdatum der aktiven Mitgliedschaft, nicht das Datum des Anteilscheins oder des Abos. Im Produktionsstand vom 28.12.2026 haben 153 von 155 Personen mit aktivem Anteilschein eine aktive Mitgliedschaft mit Aktivierungsdatum.
- Ohne aktive Mitgliedschaft bleibt die Zelle leer. Frühere, beendete Mitgliedschaften zählen nicht dazu.
- Eine gekündigte Mitgliedschaft zählt weiter, bis sie deaktiviert ist.
- Die Zahl wird gerundet, nicht abgeschnitten: Kurz vor dem fünften Jahrestag steht `5.0`.
- Wer mehrere Anteilscheine hat, erscheint wie bisher mehrmals, jeweils mit demselben Wert.

Nicht Teil: die Listen der gekündigten, unbezahlten und ehemaligen Anteilscheine sowie jene pro Mitglied, die API, der Django-Admin und die Anzeige für Mitglieder.

## Capabilities

### New Capabilities

Keine.

### Modified Capabilities

- `share-admin`: Die Liste der aktiven Anteilscheine enthält zusätzlich die Spalte «Mitgliedschaftsjahre».

## Impact

- Code: `gartenberg/views.py`, neuer Template-Filter unter `gartenberg/templatetags/gartenberg/`, bestehendes Override `manage/share/show.html`, Tests, `README.md`, `docs/e2e-testcases.md`.
- Keine Migration, keine neuen Abhängigkeiten, keine Änderung an der API.
