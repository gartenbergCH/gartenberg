# Tasks

## 1. Ablauf im Protokoll

- [x] 1.1 `JobRun.log` mit Migration; der Runner übergibt jeder Aufgabe `log`, das Zeilen mit Uhrzeit sofort speichert; `report_open_changes` nimmt das Argument entgegen. Prüfung: Tests in `test_jobs.py` zu «Ablauf im Protokoll» inklusive Fehler unterwegs; `makemigrations --check` ohne Änderung
- [x] 1.2 Ablauf in der Datenverwaltung nur beim einzelnen Lauf anzeigen, mit Zeilenumbrüchen. Prüfung: Tests, dass er dort steht, in der Liste fehlt und nicht änderbar ist
- [x] 1.3 Sperre gegen gleichzeitige Läufe und Abschluss hängender Läufe, Migration schliesst bestehende zuerst ab. Prüfung: Tests zu «Nie gleichzeitig»; bestehende Tests zu «Kein doppelter Lauf» bleiben grün
- [x] 1.4 Vorschau in `daily_job`, Runner und `run_jobs --preview`, Feld `JobRun.preview`. Prüfung: Tests zu «Vorschau einer Aufgabe»; `--preview` ohne angebotene Vorschau bricht mit Fehler ab
- [x] 1.5 Knöpfe «Jetzt ausführen» und «Vorschau» bei den Aufgabenläufen, Berechtigung `run_jobs`, Start als eigener Prozess über `run_jobs --run <id>`. Prüfung: Tests zu «Start in der Datenverwaltung», GET wird abgewiesen, scheiternder Prozessstart ergibt einen fehlgeschlagenen Lauf; in `tooling/docker.sh demo` startet der Knopf die Tellidepot-Meldung und kehrt sofort zurück
- [x] 1.6 Tellidepot-Meldung hält Mutationen und Empfänger fest; Empfängerauswahl nach `gartenberg/jobs/recipients.py` verschieben. Prüfung: Tests zu «Ablauf der Meldung», ohne Namen, E-Mail-Adressen und Telefonnummern; bestehende Tests zu «Empfänger der Meldung» bleiben grün
- [x] 1.7 README «Wiederkehrende Aufgaben»: Ablauf mit Ids statt Personendaten, Start in der Datenverwaltung, Vorschau, Beispiel mit `log`. Prüfung: Die Beispielaufgabe läuft mit `tooling/docker.sh manage run_jobs beispiel` und zeigt ihren Ablauf; danach wieder entfernen
- [x] 1.8 Fehlermails an Mitglieder mit der Berechtigung `receive_job_failures`, ohne Zugewiesene an die allgemeine Kontaktadresse; Migration und README. Prüfung: Tests zu «Fehlermeldung» und «Empfänger der Fehlermeldung»; `makemigrations --check` ohne Änderung

## 2. Einstellungen

- [x] 2.1 Modelle `BrevoAccount` und `BrevoProtectedAddress` mit Berechtigung `view_contact_sync`, Validierung, Migration. Prüfung: Tests zu doppelter Nummer, freiwilligen Listen, inaktiv als Standard, ungültiger und doppelter Adresse (auch in anderer Schreibweise)
- [x] 2.2 Admin für beide Modelle mit Anzeige, ob der Schlüssel gesetzt ist. Prüfung: Tests, dass der Schlüssel nirgends in der Antwort steht und ohne Berechtigung kein Zugriff besteht
- [x] 2.3 `settings.py`: beide Schlüssel, `BREVO_API_URL`, Abschaltung bei DEBUG und Staging. Prüfung: Tests zu «Konto aktivieren», «Unvollständige Einrichtung» und «Testumgebungen», bei denen jede HTTP-Anfrage den Test scheitern lässt

## 3. Abgleich

- [x] 3.1 `gartenberg/brevo/client.py`. Vorher die Brevo-Referenz zu den fünf verwendeten Aufrufen lesen. Prüfung: Tests mit gefälschten Antworten zu Blättern, geänderter Anzahl, Wiederholungen, 429, Weiterleitung und Zeitlimite; `PUT` enthält weder `email` noch `emailBlacklisted`; Fehlertexte enthalten weder Schlüssel noch Adresse
- [x] 3.2 `gartenberg/brevo/targets.py`. Prüfung: Tests zu «Hauptbezüger», «Nebenbezüger», «Genossenschafter ohne Abo» und «Interessierte» inklusive erstem und letztem Tag; niemand hat zwei Rollen; gleiche Zahl Abfragen bei 2 und 10 Personen
- [x] 3.3 `plan()` in `gartenberg/brevo/sync.py`. Prüfung: Tests ohne HTTP zu jeder Zeile der Tabelle in design.md, zu «Zuordnung über die E-Mail-Adresse», «Kontakt und Blockierung bleiben erhalten», «Löschen» und «Geschützte Adressen»; der Plan auf dem Ergebnis eines Plans ist leer
- [x] 3.4 Ausführung mit Prüfung vor der ersten Änderung, Fehlerbehandlung, Ergebnis und Ablauf. Prüfung: Tests mit einem nachgebildeten Brevo im Speicher zu «Prüfung vor der ersten Änderung», «Fehler bei einzelnen Kontakten», «Ergebnis ohne Personendaten» und «Ablauf des Abgleichs»; keine Zeile enthält Name oder E-Mail-Adresse der Testpersonen
- [x] 3.5 Aufgabe `brevo-sync` (Startstunde 6) mit Bericht. Prüfung: Tests zu «Täglicher Abgleich», «Änderungsbericht» und «Empfänger»; bei zwei fehlerhaften Konten genau eine Fehlermail
- [x] 3.6 Vorschau des Abgleichs. Prüfung: Tests zu «Vorschau», auch mit inaktivem Konto; ihre Zeilen entsprechen dem folgenden Lauf, und es entsteht keine schreibende Anfrage und keine Mail
- [x] 3.7 README-Abschnitt «Kontaktsync»: Listen und Regeln, Einstellungen, Löschen und geschützte Adressen, Berechtigung, Vorschau, Verhalten auf Staging; die drei Umgebungsvariablen in der Tabelle. Prüfung: Angaben stimmen mit der Spezifikation überein

## 4. Blockierte Kontakte

- [x] 4.1 `gartenberg/brevo/blocked.py` und Aufgabe `brevo-blocked` nach `brevo-sync`, mit Mail und Ablauf. Prüfung: Tests zu «Tägliche Meldung», «Meldung nur für ein aktives Konto», «Ausnahmelisten», «Meldung nicht möglich» und «Empfänger und Protokoll der Meldung»; Test der Reihenfolge der beiden Aufgaben
- [x] 4.2 Seite `manage/contact-sync` mit Menüeintrag. Prüfung: Tests zu «Menüeintrag und Zugriff», «Übersicht der blockierten Kontakte» und «Übersicht nicht verfügbar»
- [x] 4.3 README: Seite und Meldung im Abschnitt «Kontaktsync», Menü in der Liste der angepassten Seiten. Prüfung: Angaben stimmen mit der Spezifikation überein

## 5. E2E

- [x] 5.1 Brevo-Stub als eigener Dienst in `e2e/compose-e2e.yml` (kleiner Python-Server im Image der Anwendung) mit Listen und Kontakten, `BREVO_API_URL` und Testschlüssel für die Anwendung. Prüfung: Stack startet, bestehende Tests bleiben grün
- [x] 5.2 `e2e/pages/admin_contact_sync_page.py` und `e2e/tests/test_admin_contact_sync.py` (vorher `docs/e2e-reference.md` lesen): Hinweis ohne Einrichtung, Konto in der Datenverwaltung erfassen, Seite über das Menü öffnen, blockierten Kontakt mit Listennamen und Link prüfen, Vorschau des Abgleichs über den Knopf starten und ihren Ablauf prüfen, Konto wieder entfernen; Screenshots an den Schlüsselmomenten. `docs/e2e-testcases.md` ergänzen. Prüfung: neuer Test grün, auch zweimal hintereinander

## 6. Gesamtprüfung

- [x] 6.1 `tooling/docker.sh test`, `tooling/docker.sh lint` und `tooling/docker.sh e2e` ausführen. Prüfung: alle grün, E2E-Laufzeit unter 4 Minuten
- [x] 6.2 Annahmen zu Brevo mit einem eigenen Testkontakt und zwei Testlisten prüfen, nach Freigabe durch Patrick und mit dem Schlüssel aus dessen Umgebung: Ein blockierter Kontakt wechselt per `PUT` die Liste und erhält einen neuen Namen. Prüfung: Er bleibt blockiert, nicht gesendete Felder sind unverändert; danach Kontakt und Listen löschen
- [x] 6.3 Sollbestände mit dem Dashboard vergleichen: in `tooling/docker.sh dump-up` die vier SQL-Abfragen aus `JdbcKontaktRepository` und `JdbcAboRepository` und `targets.py` auf demselben Dump ausführen, nur lesend, mit einem Skript ausserhalb des Repos. Prüfung: je Liste dieselben Personen mit gleichem Namen; jede Abweichung ist begründet
- [x] 6.4 Vorschau mit aktuellem Produktionsdump lokal gegen das echte Brevo ausführen, für das Konto GartenBerg (`BREVO_API_URL` gesetzt, Konto inaktiv; Irene folgt nach dem Deployment, siehe unten), nach Freigabe durch Patrick und kurz nach einem Lauf des Dashboards. Prüfung: null Änderungen, oder jede ist begründet

## Workflow follow-up

- Einführung nach dem Migration Plan in design.md: Aktiviert wird erst, wenn die Vorschau in der Produktion nach einem Lauf des Dashboards keine unbegründete Änderung zeigt. Am Folgetag Protokoll, Ablauf und Mails prüfen.
- Irene nach dem Deployment (Entscheid Patrick vom 30.12.2026): Das Konto lässt nur freigegebene IP-Adressen zu, die Vorschau dagegen steht deshalb noch aus. Vorgehen in Schritt 7 des Migration Plans.
- Im Dashboard die Synchronisation, die Meldung und die Seite entfernen (Repository gartenberg-dashboard), den Teilschritt für Irene erst nach dessen Umstellung.
