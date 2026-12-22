# Proposal

## Why

Ein Teil der Anteilscheine ist nur ausgeliehen. Das lässt sich heute nirgends strukturiert erfassen, und Abnehmer der API können es nicht erkennen, obwohl es zum Beispiel für die Rückzahlung relevant ist.

## What Changes

- **Admin:** Anteilscheine erhalten die Checkbox «Ausgeliehen». Sie ist beim Erfassen und Bearbeiten setzbar und standardmässig nicht gesetzt.
- **Listen «Aktive Anteilscheine»** (`/manage/share`) **und «Gekündigte Anteilscheine»** (`/manage/share/canceled`): neue Spalte «Ausgeliehen» mit `ja` oder `nein`, sortierbar und filterbar wie die übrigen Spalten.
- **API** (`GET /api/shares/{id}` und `GET /api/shares`): neues Feld `borrowed` (Boolean, nie `null`). Andere Endpunkte liefern keine Angaben zu Anteilscheinen und bleiben unverändert.

### Annahmen

- «Ausgeliehen» heisst: Das Mitglied hält den Anteilschein, hat ihn aber nur geliehen. Wer ihn ausgeliehen hat, wird nicht strukturiert erfasst; dafür bleiben die Notizen.
- Das Flag ist eine reine Information. Rückzahlung, Kündigung und die Zählung der Anteilscheine in juntagrico verhalten sich wie bisher.
- Bestehende Anteilscheine gelten als nicht ausgeliehen, bis jemand das Flag setzt.

Nicht Teil: Anzeige für Mitglieder, Spalte in den Listen «Unbezahlt» und «Ehemalige» sowie pro Mitglied, Spalte, Filter und Export in der Anteilschein-Liste des Django-Admins, API-Filter nach `borrowed`, Setzen über die API.

## Capabilities

### New Capabilities
- `share-admin`: GartenBerg-spezifische Angaben zu Anteilscheinen in der Verwaltung, zuerst das Flag «Ausgeliehen» im Admin-Formular und in den Listen der aktiven und gekündigten Anteilscheine.

### Modified Capabilities
- `api-share-data`: Anteilscheine enthalten zusätzlich `borrowed`.

## Impact

- Code: `gartenberg/models.py`, neue Migration, `gartenberg/admin.py`, `gartenberg/api.py`, `gartenberg/views.py`, `gartenberg/urls.py`, zwei Template-Overrides, Tests, `README.md`.
- Datenbank: eine neue Tabelle im GartenBerg-Schema; Tabellen von juntagrico bleiben unverändert.
- API: rückwärtskompatibel, die OpenAPI-Spezifikation wächst um ein Feld.
- Betrieb: Ausgeliehene Anteilscheine müssen nach dem Deployment einmalig markiert werden. Bis dahin liefert die API für sie `false`.
- Nebenbei: Der CSV-Export der Abos übernimmt die Berechtigung direkt von juntagricos `SubscriptionView` statt als Kopie. Das Verhalten bleibt gleich.
- Keine neuen Abhängigkeiten.
