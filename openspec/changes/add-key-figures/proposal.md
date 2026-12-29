# Proposal

## Why

Die Kennzahlen der Genossenschaft stehen heute in einer separaten Anwendung (gartenberg-dashboard), die auf einer nächtlichen Kopie der Betriebsdaten arbeitet und schrittweise abgelöst werden soll. Als erster Schritt kommen Jahres- und Tageskennzahlen dorthin, wo die Daten liegen, und zeigen damit immer den aktuellen Stand.

## What Changes

- Neuer Menüpunkt «Kennzahlen» im Adminmenü mit drei Seiten:
  - **Jahreskennzahlen:** alle bisherigen Kennzahlen über die Betriebsjahre, als Diagramm mit Beschreibung und Wertetabelle.
  - **Aboverlauf:** Anzahl aktiver Abos über einen wählbaren Zeitraum.
  - **Anteilscheinverlauf:** Anzahl aktiver Anteilscheine über einen wählbaren Zeitraum.
- Eigene Berechtigung «Kennzahlen ansehen», die in der Datenverwaltung einer Gruppe zugewiesen wird.
- Alle Werte werden beim Aufruf aus den Betriebsdaten berechnet. Es gibt keine gespeicherten Momentaufnahmen und keine Aufgabe zum Nachberechnen.
- Frühere Abo-Preise werden als Einstellung gepflegt, damit eine Preisänderung den Umsatz vergangener Jahre nicht verändert.

Zählregeln werden aus dem Dashboard (UC-002) übernommen, das Layout folgt juntagrico.

Entfällt gegenüber dem Dashboard: PDF-Export, gespeicherte Werte und Nachberechnung, Anzeige des Datenstands, Umschalten zwischen Tabelle und Diagramm (beides steht auf der Seite), gegenseitiges Hervorheben von Tabellenzeile und Linie.

Nicht enthalten: Entfernen der Ansichten aus dem Dashboard (anderes Repository, nach dem Abgleich) und dessen übrige Funktionen.

## Capabilities

### New Capabilities

- `key-figures-yearly`: Jahreskennzahlen zu Abos, Genossenschaftern, Umsatz und Arbeitseinsätzen im Vergleich der Betriebsjahre.
- `key-figures-history`: Verlauf der aktiven Abos und der aktiven Anteilscheine über einen wählbaren Zeitraum.

### Modified Capabilities

Keine.

## Impact

- Code: neues Paket `gartenberg/key_figures/`, Templates, Menü-Eintrag über `juntagricoapp.py`, Routen in `gartenberg/urls.py`, Einstellungen in `gartenberg/settings.py`.
- Datenbank: eine Migration nur für die Berechtigung (Tabelle ohne Datensätze).
- Abhängigkeit: Chart.js, als statische Datei im Repository. Die Version steht in `package.json` und wird von Dependabot aktualisiert, ein Workflow zieht die Datei im selben PR nach.
- CI: `.github/dependabot.yml`, `build.yml` und ein neuer Workflow; Skript `tooling/sync_assets.py`.
- Tests und Doku: Django-Tests, E2E-Tests inklusive Prüfung der Diagramme gegen Änderungen an Chart.js, `docs/e2e-testcases.md`, README.
- Betrieb: Nach dem Deployment muss die Berechtigung den gewünschten Gruppen zugewiesen werden.
- Keine Änderung an der API oder an juntagrico.
