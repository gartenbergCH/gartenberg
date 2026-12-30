# Proposal

## Why

Wie viele Plätze in Arbeitseinsätzen ausgeschrieben und belegt sind, lässt sich nur im separaten GartenBerg-Dashboard zwischen zwei Jahren vergleichen («Arbeitseinsätze Jahresvergleich»), auf einer Kopie der Betriebsdaten. Die Auswertung gehört dorthin, wo die Einsätze verwaltet werden: mit aktuellen Daten und ohne zweite Anwendung.

## What Changes

- Neuer Menüpunkt «Jahresvergleich» unter «Arbeitseinsätze».
- Tabelle mit einer Zeile je Monat und für zwei Jahre nebeneinander: ausgeschriebene Plätze und belegte Einsätze, je mit laufendem Total seit Jahresbeginn, dazu das Gesamttotal.
- Auswahl der beiden Jahre aus den letzten sechs Jahren; vorausgewählt sind das Vorjahr und das laufende Jahr.

Zählregeln und Darstellung entsprechen dem Dashboard, mit zwei bewussten Abweichungen:
- Ein ungültiges Jahr in der Adresse führt zur Vorauswahl statt zu einer Fehlerseite, wie auf der Seite «Nachholen».
- Der Hinweis auf veraltete Daten entfällt, weil die Seite direkt auf den Betriebsdaten arbeitet.

Nicht enthalten: Diagramm, Export, Aufteilung nach Tätigkeitsbereich, Entfernen der Funktion im Dashboard (eigenes Repository, separat nach der Einführung).

## Capabilities

### New Capabilities
- `assignment-year-comparison`: Vergleich der ausgeschriebenen Plätze und belegten Einsätze zweier Jahre je Monat.

### Modified Capabilities
Keine. `assignment-catch-up` regelt nur seinen eigenen Menüpunkt; `key-figures-yearly` zeigt Einsätze je Jahr bis zum Stichtag und bleibt unverändert.

## Impact

- Code: neues Modul mit Abfrage und View, Template, Route in `gartenberg/urls.py`, Ergänzung des bestehenden Menü-Overrides.
- Tests und Doku: Django-Tests, E2E-Test, `docs/e2e-testcases.md`, README.
- Keine Migration, keine neue Berechtigung oder Abhängigkeit, keine Änderung an der API oder an juntagrico.
