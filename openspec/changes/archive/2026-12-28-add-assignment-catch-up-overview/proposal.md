# Proposal

## Why

Leistet ein Abo in einem Jahr nicht alle Arbeitseinsätze, wird ihm für das Folgejahr je fehlendem Einsatz ein Bestandteil des Pakets «Einsatz nachholen» (Typ «1 Einsatz») zugewiesen. Es gibt keine Übersicht, wer in einem Jahr wie viele Einsätze nachholen muss und wie weit er ist, und das Zuweisen geht nur umständlich über die Datenverwaltung.

## What Changes

- Neuer Menüpunkt «Nachholen» unter «Arbeitseinsätze» mit einer Übersicht pro Jahr.
- Jahresauswahl vom ältesten Jahr mit einem Nachholeinsatz bis zum aktuellen Jahr; vorausgewählt ist das aktuelle. Das nächste Jahr kommt dazu, sobald dafür etwas eingetragen ist.
- Eine Zeile pro Abo mit den Personen (Link auf ihre Account-Seite), Anzahl nachzuholender, geleisteter und insgesamt benötigter Einsätze.
- Status als farbiger Punkt (grün, gelb, rot) mit Legende.
- Formular «Nachholeinsätze eintragen»: Person, Jahr (aktuelles oder nächstes) und Anzahl wählen; das System legt die Bestandteile mit den richtigen Daten an.

Nicht enthalten: automatisches Ermitteln der fehlenden Einsätze aus dem Vorjahr, Löschen oder Ändern von Nachholeinsätzen (weiterhin in der Datenverwaltung, das Abo ist verlinkt), Benachrichtigung der Mitglieder.

## Capabilities

### New Capabilities
- `assignment-catch-up`: Übersicht und Eintragen der Arbeitseinsätze, die ein Abo in einem Jahr nachholen muss.

### Modified Capabilities
Keine. `assignment-admin` regelt nur den Wert von Zuweisungen in der Datenverwaltung.

## Impact

- Code: neue View, Formular, Template und Menü-Override in `gartenberg/`, Route in `gartenberg/urls.py`, Paketname in `gartenberg/settings.py`.
- Tests und Doku: Django-Tests, E2E-Test, Testdaten für das Paket im `Dockerfile`, `docs/e2e-testcases.md`, README.
- Keine Migration, keine neue Abhängigkeit, keine Änderung an der API oder an juntagrico. Eingetragene Bestandteile erscheinen wie bisher in der API (`part_bundle_name_contains=nachhol`).
