# Proposal

## Why

Ein Aufrufer der API soll Depotänderungen von Abos abrufen können, um daraus Prozesse zu starten. Heute liefert die API nur das aktuelle Depot; weder ein ausstehender noch ein erfolgter Wechsel ist erkennbar.

## Sind Depotänderungen rückwirkend ermittelbar?

Mit den vorhandenen Daten nicht. juntagrico kennt nur `depot` und `future_depot` am Abo:

- **Ausstehend:** `future_depot` ist gesetzt. Der Zeitpunkt der Meldung wird nicht gespeichert.
- **Angewendet:** `depot` wird überschrieben und `future_depot` geleert. Das alte Depot und der Zeitpunkt sind verloren.
- **Sofort wirksam:** Bei einem noch nicht aktiven Abo und bei einer direkten Änderung im Admin wird `depot` ohne Zwischenschritt überschrieben. Ein solcher Wechsel ist nie als ausstehend sichtbar.

Das Admin-Protokoll hält nur fest, dass das Feld geändert wurde, nicht die Werte, und enthält keine Wechsel durch Mitglieder. Im lokalen Produktionsdump (Dezember 2026) stehen dort 18 Einträge seit 2021: 17 direkte Änderungen des Depots, eine des zukünftigen Depots. Ein Filter auf ausstehende Änderungen allein würde diesen direkten Weg also nie erfassen.

Darum zeichnet GartenBerg Depotänderungen ab der Einführung selbst auf. Ab dann sind sie auch nach dem Anwenden abrufbar, frühere bleiben unbekannt.

## What Changes

- Jede Depotänderung eines Abos wird aufgezeichnet, unabhängig davon, ob sie vom Mitglied, über die Bestätigungsliste oder direkt im Admin ausgelöst wurde: altes und neues Depot, Zeitpunkt der Meldung, der Anwendung und eines allfälligen Rückzugs.
- Neue Endpunkte `GET /api/depot-changes` (Filter `status`, `changed_since`, `subscription_id`, `ids`) und `GET /api/depot-changes/{id}`.
- Bei der Einführung bereits ausstehende Änderungen werden übernommen, mit unbekanntem Meldezeitpunkt.
- Bestehende Endpunkte bleiben unverändert.

Nicht enthalten: Webhooks oder andere aktive Benachrichtigungen, Schreibzugriffe, eine Ansicht im Admin, die Rekonstruktion früherer Änderungen und Angaben dazu, wer die Änderung ausgelöst hat.

## Capabilities

### New Capabilities
- `api-depot-changes`: Aufzeichnung der Depotänderungen von Abos und deren Abruf über die API

### Modified Capabilities

Keine. Die neue Liste folgt den Regeln von `api-list-queries` (Filterpflicht, Paginierung, `ids`), ändert sie aber nicht.

## Impact

- `gartenberg/models.py` und eine Migration: neues Modell, Übernahme ausstehender Änderungen
- Signal-Empfänger auf dem Abo von juntagrico; keine Änderung an den Paketen
- `gartenberg/api.py`, Tests, README
- Keine neuen Abhängigkeiten
