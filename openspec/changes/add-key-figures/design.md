# Design

## Context

Motivation siehe proposal.md. Befunde aus gartenberg-dashboard, juntagrico 2.1.3 und dem lokalen Produktionsdump vom 28.12.2026:

- Das Dashboard rechnet in einer PostgreSQL-Abfrage (`JdbcJahresKennzahlenRepository`, `JdbcKennzahlenRepository`) und in Java (`Aboumsatz`). Es speichert abgeschlossene Jahre und Tageswerte in H2. Seine eigenen Migrationen halten fest, dass sich alle Werte vollständig aus den Betriebsdaten ableiten lassen.
- Die Datenmenge ist klein: rund 240 Abos, 415 Bestandteile, 380 Abo-Mitgliedschaften, 220 Anteilscheine, 2700 Einsätze, 4100 Zuweisungen.
- Die Django-Tests laufen lokal und in der CI auf SQLite, die Produktion auf PostgreSQL.
- juntagrico speichert zu einem Abo-Typ nur den aktuellen Preis. Laut Änderungsprotokoll wurden die Preise am 26.10.2023 für das Folgejahr angepasst, im November 2025 jene der Minikörbe.
- Alle Probe-Typen haben `trial_days = 90`, alle übrigen 0. Das Feld `trial` ist veraltet und überall `false`.
- juntagrico liefert keine Diagrammbibliothek mit.

## Goals / Non-Goals

**Goals:** Dieselben Zahlen wie das Dashboard oder eine begründete Abweichung; Zählregeln, die sich ohne Datenbank testen lassen.

**Non-Goals:** Cache, eigene Tabellen, Anlehnung an das Layout des Dashboards, Schnittstelle für andere Kennzahlen.

## Decisions

**Nichts speichern.** Bei dieser Datenmenge genügt es, bei jedem Aufruf neu zu rechnen. Speichern brächte einen Job, Nachführlogik bei jeder geänderten Zählregel und zwei Wahrheiten. Der einzige Verlust betrifft Eingaben, die juntagrico nicht historisiert; für die Preise siehe unten.

**In Python rechnen statt SQL portieren.** Wenige einfache ORM-Abfragen laden Bestandteile, Abos, Mitgliedschaften, Anteilscheine, Absenzen, Zuschläge und Zuweisungen mit `values_list` in kleine unveränderliche Datenklassen; reine Funktionen rechnen darauf je Jahr. Die Abfrage des Dashboards nutzt `lateral`, `date_trunc` und `generate_series` und liefe nicht auf SQLite. Die Daten werden einmal pro Aufruf geladen, nicht pro Jahr, damit die Anzahl Abfragen konstant bleibt.

**Paket `gartenberg/key_figures/`** statt eines einzelnen Moduls, weil die Regeln umfangreich sind:

| Modul | Inhalt |
|---|---|
| `data.py` | Laden, Datenklassen |
| `history.py` | aktive Abos und Anteilscheine an einem Tag, Auflösung, Wertachse |
| `revenue.py` | Aboumsatz |
| `yearly.py` | übrige Jahreskennzahlen |
| `charts.py` | Zusammenstellung der Diagramme, Bezeichnungen, Beschreibungen, Einheiten |
| `views.py` | drei Views |

`yearly.py` verwendet für «Aktive Abos» die Funktion aus `history.py`, damit beide Seiten nicht auseinanderlaufen.

**Verlauf nur für die dargestellten Tage.** Die Auflösung bestimmt zuerst die Stichtage (höchstens 90 Tages- oder gut 100 Wochenwerte, sonst ein Wert pro Monat), dann wird je Stichtag gezählt. Alle Tage zu rechnen und danach zu verdichten ergäbe dasselbe Ergebnis mit mehr Aufwand.

**Frühere Preise als Einstellung:**

```python
FORMER_SUBSCRIPTION_PRICES = {2023: {'Ganz': 1400, 'Halb': 900}}  # Schlüssel: letztes Jahr, in dem der Preis galt
```

Für Jahr und Typ gilt der Eintrag mit dem kleinsten Schlüssel ab diesem Jahr, der den Typ enthält, sonst der aktuelle Preis. Bei einer Preisänderung kommt ein Eintrag dazu. Alternativen:
- Preisänderungen per Signal festhalten, wie bei den Depotänderungen: verworfen. Preise werden im Herbst für das Folgejahr geändert, das Datum der Änderung sagt also nicht, ab wann sie gelten.
- Eigene Tabelle in der Datenverwaltung: für eine Änderung alle paar Jahre zu viel. Lässt sich später ergänzen.
- Beträge aus den Rechnungen: andere Kennzahl, nicht mit den bisherigen Werten vergleichbar.

**Korbgrössen nach Typname** (`Ganz`, `Halb`, `Mini Korb`) und Kategorien nach Name (`Gemüse`, `Hofprodukte`) in `settings.py`, wie `CATCH_UP_BUNDLE_NAME`. Ids unterscheiden sich zwischen Produktion, Demo und Tests. Im August 2026 wurden Typen umbenannt; der Fall ist real, deshalb der Hinweis bei fehlenden Namen.

**Probe-Typ über `trial_days > 0`** statt «Probe» im Namen. So bestimmt es auch juntagrico (`SubscriptionPart.is_trial`), und es übersteht eine Umbenennung. Auf dem Dump sind beide Mengen gleich.

**Eigenes Soll statt `annotate_required_assignments`.** juntagrico rechnet mit anderer Rundung und zählt Nachholeinsätze mit. Die Kennzahl soll mit den Vorjahren im Dashboard vergleichbar bleiben. Nachholeinsätze haben keine Kategorie und zählen damit wie bisher nicht zum Soll.

**Runden mit `Decimal` und `ROUND_HALF_UP`.** Pythons `round()` rundet 0.5 zur geraden Zahl.

**Datum in Schweizer Zeit.** Einsatzzeiten sind in UTC gespeichert und werden vor dem Vergleich mit Stichtag und Wochentag mit `timezone.localtime` umgerechnet. «Heute» ist `timezone.localdate()`.

**Berechtigung `gartenberg.view_key_figures`** an einem eigenen Modell ohne Datensätze und mit `default_permissions = ()`, wie es juntagrico-pg für seine Berechtigung macht. Mit `managed = False` gäbe es keine leere Tabelle, dafür bräche `dumpdata` ab. Eine bestehende Berechtigung wie `can_view_exports` hätte Umsatzzahlen ungefragt für Personen geöffnet, die sie aus anderen Gründen haben.

**Menü** über `addons.config.register_admin_menu` mit eigenem Template, aufklappbar wie juntagricos Untermenüs. Die Routen heissen `key-figures-yearly`, `key-figures-subscriptions` und `key-figures-shares` unter `manage/key-figures/`; der gemeinsame Präfix steuert das Aufklappen.

**Layout mit Bordmitteln:** `base.html` mit `wide-layout`, je Diagramm eine Bootstrap-Karte in einem Raster mit ein bis zwei Spalten, Tabellen mit `table table-sm` in `table-responsive`, Beschreibungen mehrerer Kennzahlen in einem `details`. Schnellwahl als `btn-group` aus Links. Der Zeitraum steht als GET-Parameter in der Adresse und lässt sich als Lesezeichen speichern. Datumsfelder sind `type="date"` und liefern ISO-Datum; `DATE_INPUT_FORMATS` kennt nur `%d.%m.%Y`, das Formular braucht deshalb eigene `input_formats`.

**Chart.js 4.6.4** (MIT) als Datei unter `gartenberg/static/gartenberg/external/chart.js/`, wie juntagrico seine Bibliotheken ausliefert. Ein CDN gäbe Besucherdaten weiter. Selbst gezeichnete SVG bräuchten eigenen Code für Achsen und Tooltips. Daten gelangen mit `json_script` ins Template, ein gemeinsames Skript zeichnet alle drei Seiten. Zwischenstand: hohler Punkt, gestrichelte Verbindung.

**Chart.js über Dependabot aktualisieren.** Auf PyPI gibt es kein gepflegtes Paket (letzte Stände 2015 und 2022), Dependabot braucht deshalb npm:

- `package.json` und `package-lock.json` im Wurzelverzeichnis pinnen die Version exakt und enthalten nur Chart.js. `dependabot.yml` bekommt das Ökosystem `npm`.
- `tooling/sync_assets.py` (nur Standardbibliothek, kein Node nötig) liest Version, Adresse und Prüfsumme aus `package-lock.json`, lädt das Paket, prüft die Prüfsumme und schreibt `chart.umd.min.js`. Den Verweis `sourceMappingURL` entfernt es, sonst scheitert `collectstatic` mit `ManifestStaticFilesStorage` an der fehlenden Map-Datei. Mit `--check` vergleicht es nur. Aufruf lokal über `tooling/docker.sh assets`.
- Der Job `build` führt `--check` aus. Ein PR, der nur die Version hebt, kann damit nicht gemergt werden.
- Ein Workflow für Dependabot-PRs des Ökosystems npm führt das Skript aus und committet die Datei in den PR. Ein Push mit `GITHUB_TOKEN` löst keine Workflows aus; der Workflow startet `build.yml` deshalb mit `workflow_dispatch` auf dem Branch. Die Checks `build` und `e2e` laufen so auf dem neuen Commit, das bestehende Auto-Merge für Patch und Minor greift danach, Majors bleiben manuell.

Die Datei bleibt eingecheckt, damit Hosting, Tests und lokaler Server ohne zusätzlichen Build-Schritt auskommen. Alternativen: Node-Stufe im Dockerfile (deckt Tests, `runserver` und ein Hosting ohne dieses Dockerfile nicht ab); nur der `--check` und Nachziehen von Hand (einfacher, aber jeder PR bleibt liegen; Rückfalllösung, falls der gestartete Lauf nicht als Pflicht-Check zählt).

**E2E-Tests als Schutz vor Änderungen an Chart.js.** Eine Seite kann fehlerfrei laden und trotzdem falsch zeichnen, weil Chart.js unbekannte Optionen stillschweigend ignoriert. Die Tests prüfen deshalb das Ergebnis im Browser, je Diagramm über `Chart.getChart(canvas)`: Anzahl Linien und Werte entsprechen der Tabelle, die Zeichenfläche ist nicht leer, Achsenbereich (0 bis 100 % bzw. Hunderterschritte) und Legende stimmen, ein Tooltip erscheint mit formatiertem Wert, der Zwischenstand ist gestrichelt. Fehler und Warnungen in der Browserkonsole lassen den Test scheitern. Ein Pixelvergleich von Screenshots wäre strenger, scheitert aber an jeder Kleinigkeit der Darstellung; Screenshots entstehen nur zur Sichtkontrolle.

**Abgleich mit dem Dashboard** in zwei Stufen, damit die Ursache einer Abweichung eindeutig ist:

1. *Gleiche Daten:* Originalabfragen und `Aboumsatz` gegen die neue Berechnung auf demselben Dump, mit demselben Stichtag. Eine Differenz ist hier immer eine andere Regel oder ein Fehler.
2. *Angezeigte Werte:* neue Berechnung gegen die im Dashboard gespeicherten Werte. Was erst hier abweicht, stammt aus Daten, die nach dem Speichern geändert wurden, oder aus einer seither geänderten Zählregel.

Jede Abweichung bekommt eine Ursache: Fehler in der neuen Berechnung (beheben), Fehler oder Schwäche im Dashboard (bessere Regel übernehmen, Spezifikation anpassen), geänderte Betriebsdaten (belegen) oder bewusste Änderung. Gleichheit ist also kein Selbstzweck, ein Fehler des Dashboards wird nicht nachgebaut. Ergebnis (`abgleich.md`): In Stufe 1 ist alles gleich, in Stufe 2 weichen nur Kennzahlen ab, deren Betriebsdaten nachträglich korrigiert wurden. Einzige bewusste Regeländerung ist die Erkennung der Probe-Typen über `trial_days`, auf dem Dump ohne Wirkung. Das Repository ist auf GitHub, deshalb hält `abgleich.md` Ursachen fest, aber keine Produktionswerte.

## Risks / Trade-offs

- [Preisänderung ohne Eintrag in `FORMER_SUBSCRIPTION_PRICES`] → Umsatz vergangener Jahre ändert sich unbemerkt. README beschreibt den Schritt; die Beschreibung der Kennzahl nennt, womit gerechnet wird.
- [Benötigte Einsätze eines Typs werden geändert] → Soll vergangener Jahre ändert sich, da juntagrico auch dies nicht historisiert. Akzeptiert: gleich verhält sich `/manage/assignments`.
- [Gelöschte oder korrigierte Datensätze wirken auf die Vergangenheit] → gewollt; einzelne Tageswerte können von den im Dashboard gespeicherten abweichen.
- [Preise vor 2024] → nur für «Ganz» und «Halb» bekannt, Probekörbe rechnen wie im Dashboard mit dem heutigen Preis.
- [Übertragungsfehler bei den Zählregeln] → Abgleich in zwei Stufen, siehe oben.
- [Durch `workflow_dispatch` gestartete Checks zählen nicht als Pflicht-Checks oder Dependabot-Token reicht nicht] → am ersten Dependabot-PR prüfen, siehe tasks.md; Rückfalllösung oben.
- [Dependabot aktualisiert einen PR mit fremdem Commit nicht mehr selbst] → bei Konflikten `@dependabot recreate`.

## Migration Plan

1. Deployment mit Migration (nur Berechtigung).
2. In der Datenverwaltung «Kennzahlen ansehen» den gewünschten Gruppen zuweisen; bis dahin sehen nur Superuser die Seiten.
3. Nach dem Abgleich können die Ansichten im Dashboard entfallen (dort umzusetzen).

Rückbau durch Zurücksetzen des Codes; es gehen keine Daten verloren.
