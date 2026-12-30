# Tasks

## 1. Jahresvergleich

- [x] 1.1 Abfragen und Aufbau der zwölf Monate mit laufendem Total und Gesamttotal in `gartenberg/year_comparison.py` gemäss design.md. Prüfung: Tests in `gartenberg/tests/test_year_comparison.py` zu «Ausgeschriebene Plätze und belegte Einsätze» und «Monatstabelle mit laufendem Total» grün, inklusive Job mit mehreren Zuweisungen (Plätze nicht vervielfacht), Job mit unendlich vielen Plätzen und Beginn kurz nach Mitternacht am 1. Januar
- [x] 1.2 `YearComparisonView`, Route `manage/assignments/year-comparison` und Template `gartenberg/templates/gartenberg/year_comparison.html` mit Jahresauswahl, Tabelle und Hinweis. Prüfung: Tests zu Zugriff mit und ohne Berechtigung, Vorauswahl, sechs angebotenen Jahren, Auswahl zweier Jahre, ungültigen Jahren und Jahr ohne Einsätze; Zahl der Abfragen hängt nicht von der Zahl der Einsätze ab
- [x] 1.3 Menüpunkt «Jahresvergleich» in `gartenberg/templates/juntagrico/menu/admin/assignments.html`. Prüfung: Test findet «Übersicht», «Nachholen» und «Jahresvergleich», Untermenü auf der neuen Seite aufgeklappt, ohne Berechtigung kein Eintrag
- [x] 1.4 README: kurzer Abschnitt «Jahresvergleich der Arbeitseinsätze» (Zweck, Adresse, Zählregeln) und Eintrag beim Menü-Override. Prüfung: Angaben stimmen mit der Spezifikation überein

## 2. E2E

- [x] 2.1 `e2e/pages/admin_year_comparison_page.py` und `e2e/tests/test_admin_year_comparison.py` (vorher `docs/e2e-reference.md` lesen): über das Menü öffnen, Vorauswahl und zwölf Monate prüfen, andere Jahre vergleichen; Screenshots an den Schlüsselmomenten. `docs/e2e-testcases.md` ergänzen. Prüfung: neuer Test grün, Screenshots zeigen eine lesbare Tabelle

## 3. Gesamtprüfung

- [x] 3.1 `tooling/docker.sh test`, `tooling/docker.sh lint` und `tooling/docker.sh e2e` ausführen. Prüfung: alle grün, E2E-Laufzeit unter 4 Minuten
- [x] 3.2 Seite mit dem Produktionsstand (`tooling/docker.sh dump-up`, Postgres) öffnen und die Gesamttotale direkt mit der SQL-Abfrage aus dem Dashboard (`JdbcArbeitseinsatzRepository.monatsStatistik`) auf derselben Datenbank vergleichen. Prüfung: Monatswerte für 2022 bis 2026 gleich; Abweichungen nur durch Jobs, die in Schweizer Zeit in einem anderen Monat liegen
