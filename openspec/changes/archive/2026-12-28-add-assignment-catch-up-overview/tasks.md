# Tasks

## 1. Übersicht

- [x] 1.1 `CATCH_UP_BUNDLE_NAME` in `gartenberg/settings.py` und Abfragen in `gartenberg/catch_up.py` (Nachholeinsätze je Zeitraum, angebotene Jahre, Abos mit Anzahl, geleistet, angemeldet, benötigt) sowie `catch_up_status`. Prüfung: Tests in `gartenberg/tests/test_catch_up.py` zu «Nachholeinsatz», «Jahresauswahl», «Geleistete und benötigte Einsätze» und «Status» grün, inklusive Abo mit zwei Personen und zwei Nachholeinsätzen (keine verdoppelten Summen)
- [x] 1.2 `CatchUpView`, Route `manage/assignments/catch-up` und Template mit Jahresauswahl, Tabelle, Legende und Leerhinweis. Prüfung: Tests zu Zugriff, Zeile pro Abo, Link auf `/manage/account/<id>` mit und ohne Berechtigung, ungültigem Jahr; Zahl der Abfragen bei 2 und 10 Abos gleich
- [x] 1.3 Menü-Override `gartenberg/templates/juntagrico/menu/admin/assignments.html` mit «Nachholen». Prüfung: Test findet «Übersicht» und «Nachholen», Untermenü auf der neuen Seite aufgeklappt, ohne Berechtigung kein Eintrag

## 2. Eintragen

- [x] 2.1 Formular und Anlegen der Bestandteile in `gartenberg/catch_up.py` gemäss design.md, inklusive Bestimmen des Abos und `LogEntry`. Prüfung: Tests zu Daten der Bestandteile, Soll im gewählten und im Folgejahr, Mitbezüger, weiteren Einsätzen, Abo ab Jahresmitte, keinem und mehreren Abos, Anzahl 0 und 11, Rollback bei einem Fehler
- [x] 2.2 Formular in View und Template einbinden (Berechtigung `juntagrico.add_subscriptionpart`, Redirect, Meldungen, Hinweis bei fehlender Konfiguration). Prüfung: Tests zu Redirect auf das gewählte Jahr, Meldung, `403` ohne Berechtigung, fehlendem Paket
- [x] 2.3 README, Abschnitt «Nachholeinsätze»: Zweck, Paketname, Bedeutung der Farben, Korrektur über die Datenverwaltung. Prüfung: Angaben stimmen mit der Spezifikation überein

## 3. E2E

- [x] 3.1 Paket «Einsatz nachholen» mit Typ «1 Einsatz» als Fixture anlegen und im `Dockerfile` nach `generate_testdata` laden. Prüfung: `tooling/docker.sh demo` zeigt die Seite ohne Konfigurationshinweis; der Typ erscheint nicht im Anmelde-Wizard
- [x] 3.2 `e2e/pages/admin_catch_up_page.py` und `e2e/tests/test_admin_catch_up.py` (vorher `docs/e2e-reference.md` lesen): über das Menü öffnen, Einsätze für eine Person eintragen, Zeile mit Anzahl, Status und Legende prüfen, über den Namen auf die Account-Seite; Screenshots an den Schlüsselmomenten. `docs/e2e-testcases.md` ergänzen. Prüfung: neuer Test grün

## 4. Gesamtprüfung

- [x] 4.1 `tooling/docker.sh test`, `tooling/docker.sh lint` und `tooling/docker.sh e2e` ausführen. Prüfung: alle grün, E2E-Laufzeit unter 4 Minuten
- [x] 4.2 Seite mit dem Produktionsstand (`tooling/docker.sh dump-up`, Postgres) öffnen und mit `/manage/assignments` vergleichen. Prüfung: benötigt gleich, geleistet plus angemeldet gleich der dortigen Zahl
