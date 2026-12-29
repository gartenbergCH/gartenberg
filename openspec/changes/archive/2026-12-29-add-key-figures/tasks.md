# Tasks

## 1. Verlauf berechnen

- [x] 1.1 `gartenberg/key_figures/data.py`: Datenklassen und Laden der Betriebsdaten in konstant vielen Abfragen. Prüfung: Test in `gartenberg/tests/test_key_figures.py` mit gleicher Zahl Abfragen bei 2 und 10 Abos
- [x] 1.2 `history.py`: aktive Abos und Anteilscheine je Stichtag, Datenbeginn, Auflösung, Stichtage, Wertachse. Prüfung: Tests zu allen Szenarien in `key-figures-history` ausser Zugriff und Zeitraumwahl, inklusive Austritt des Hauptbezügers

## 2. Jahreskennzahlen berechnen

- [x] 2.1 `yearly.py`: Bewegungen, Ferienstops, Probeabos, Bestände, Hofprodukte. Prüfung: Tests zu den zugehörigen Szenarien in `key-figures-yearly`
- [x] 2.2 `yearly.py`: geleistet, Soll, fehlend, erfüllte Einsatzpflicht, Samstage. Prüfung: Tests zu den Szenarien, dazu Schaltjahr, Rundung bei 0.5, Wechsel des Abos während des Jahres und Einsatz kurz nach Mitternacht Schweizer Zeit
- [x] 2.3 `revenue.py` mit `FORMER_SUBSCRIPTION_PRICES` in `settings.py`. Prüfung: Tests zu «Aboumsatz», «Laufzeit für den Umsatz» und «Frühere Abo-Preise», inklusive zweier Preisstände
- [x] 2.4 Vergleich mit den Originalabfragen auf dem Produktionsdump (`tooling/docker.sh dump-up`) gemäss design.md, «Abgleich mit dem Dashboard»: jede Jahreskennzahl für jedes Jahr, beide Verläufe für jeden Tag seit Datenbeginn. Prüfung: das bereits begonnene `abgleich.md` in diesem Change listet jede Kennzahl als «gleich» oder mit begründeter Abweichung, ohne Produktionswerte; keine Abweichung ist unerklärt. Dabei Antwortzeit messen, Ziel unter 1 s
- [x] 2.5 Vergleich mit den im Dashboard angezeigten Werten anhand des PDF-Exports vom 29.12.2026, mit einem frischen Dump. Die in `abgleich.md` offenen Ursachen (Genossenschafter 2023 bis 2025, geleistete Einsätze) mit einem Dump von vor November 2026 klären, sofern das Backup so weit zurückreicht. Prüfung: jede Abweichung in `abgleich.md` begründet, Patrick hat sie bestätigt
- [x] 2.6 Ist eine Zählregel des Dashboards falsch oder in juntagrico besser gelöst: Regel in `key-figures-yearly` bzw. `key-figures-history` anpassen, Test ergänzen, Grund in `abgleich.md` festhalten. Prüfung: `openspec validate add-key-figures --strict` und Tests grün

## 3. Seiten

- [x] 3.1 Berechtigung `gartenberg.view_key_figures` mit Migration, Routen, Menü-Eintrag. Prüfung: `makemigrations --check` ohne Änderung; Tests zu Zugriff und Menü mit und ohne Berechtigung auf allen drei Seiten
- [x] 3.2 `package.json`, `package-lock.json` (Chart.js exakt gepinnt), `tooling/sync_assets.py` mit `--check`, Kommando `tooling/docker.sh assets`; damit erzeugte Datei einchecken. Prüfung: `--check` ist grün und wird rot, wenn Version oder Datei verändert ist; `collectstatic` im Image-Build läuft durch
- [x] 3.3 Dependabot und CI: Ökosystem `npm` in `dependabot.yml`, `--check` und `workflow_dispatch` in `build.yml`, Workflow zum Nachziehen der Datei gemäss design.md. Prüfung: Workflows mit `actionlint` fehlerfrei
- [x] 3.4 Gemeinsames Diagramm-Skript, Seiten «Aboverlauf» und «Anteilscheinverlauf» mit Zeitraumwahl, Diagramm und Tabelle. Prüfung: Tests zu «Zeitraum wählen» und «Datenbeginn»
- [x] 3.5 `charts.py` und Seite «Jahreskennzahlen» mit Karten, Beschreibungen, Tabellen und Hinweisen. Prüfung: Tests zu Reihenfolge, Jahren ohne Werte, Formatierung, Zwischenstand, fehlenden Abo-Typen und leeren Betriebsdaten
- [x] 3.6 README-Abschnitt «Kennzahlen»: Seiten, Berechtigung, Vorgehen bei einer Preisänderung, Aktualisierung von Chart.js; Kommando `assets` in `AGENTS.md`. Prüfung: Angaben stimmen mit Einstellungen und Spezifikation überein

## 4. E2E

- [x] 4.1 E2E-Test `e2e/tests/test_admin_key_figures.py` mit Page Object (vorher `docs/e2e-reference.md` lesen): drei Seiten über das Menü öffnen, Schnellwahl im Verlauf, Screenshots an den Schlüsselmomenten; `docs/e2e-testcases.md` ergänzen. Prüfung: `tooling/docker.sh e2e` grün und unter 4 Minuten
- [x] 4.2 E2E-Prüfung der Diagramme gemäss design.md, «E2E-Tests als Schutz vor Änderungen an Chart.js». Prüfung: Test wird rot bei fehlender Chart.js-Datei, bei falsch benannter Achsenoption und bei Chart.js 2.9.4 (grosse Änderungen an den Optionen); danach mit 4.6.4 grün
- [x] 4.3 Gesamtlauf und Sichtkontrolle auf dem Produktionsdump, auch in schmaler Fensterbreite. Prüfung: `tooling/docker.sh lint` und `tooling/docker.sh test` grün, Diagramme lesbar

## Workflow follow-up

- Nach dem Push am ersten Dependabot-PR für Chart.js prüfen: Datei nachgezogen, `build` und `e2e` auf dem neuen Commit gelaufen und als Pflicht-Checks anerkannt.
