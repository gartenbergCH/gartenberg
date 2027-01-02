# Tasks

## 1. Berechtigung umbenennen

- [ ] 1.1 Bezeichnung von `receive_unpaid_bills` in `gartenberg/models.py` auf «Meldung zu Rechnungen erhalten» ändern, Migration `0029` erzeugen (`tooling/docker.sh manage makemigrations gartenberg`) und um `RunPython` gemäss design.md ergänzen; README-Tabelle anpassen. Prüfung: Ein Test belegt, dass eine bestehende Zeile samt Zuweisung am Benutzer und über eine Gruppe erhalten bleibt und neu heisst, und dass der Rückweg den alten Namen setzt; `gartenberg/tests/test_migrations.py` ist grün

## 2. Meldung erweitern

- [ ] 2.1 `payments.py` gemäss design.md in `gartenberg/reports/shares.py` und `bills.py` aufteilen, Tests entsprechend auf `test_reports_shares.py` und `test_reports_bills.py`, noch ohne Änderung am Verhalten. Prüfung: Die verschobenen Tests sind unverändert grün
- [ ] 2.2 `pending_bills()` und `unannounced_bills()` in `bills.py`. Prüfung: Tests zu allen Szenarien von «Meldung anstehender», «unveröffentlichter» und «nicht angekündigter Rechnungen», dazu ein Vergleich der anstehenden Mitglieder mit dem Kontext der Seite `jb:pending-bills-list` je Geschäftsjahr
- [ ] 2.3 `report_bills(log)` mit Betreff, Ergebnis und Ablauf, Template `unpaid_bills.txt` durch `bills.txt` mit vier Abschnitten ersetzen, Bezeichnung und Kommentar in `gartenberg/scheduled.py`. Prüfung: Tests zu «Gemeinsame Mail zu den Rechnungen», zu den Links und zum Protokoll; die bestehenden Tests zu unbezahlten Rechnungen sind an Betreff und Ergebnis angepasst und verwenden angekündigte Rechnungen
- [ ] 2.4 Gemeinsame Regeln in `gartenberg/tests/test_reports.py` prüfen und wo nötig anpassen. Prüfung: grün für alle sieben Meldungen, auch «Protokoll ohne Personendaten»
- [ ] 2.5 README: Meldung unter «Neue Funktionen»; bei den Links festhalten, dass jene zu anstehenden, unveröffentlichten und nicht angekündigten Rechnungen das Recht für die Buchhaltung (`is_book_keeper`) brauchen. Purpose in `openspec/specs/unpaid-items-reports/spec.md` um die übrigen Punkte zu den Rechnungen erweitern. Prüfung: Bezeichnungen entsprechen Migration und `scheduled.py`, `openspec validate --specs --strict` meldet für diese Spezifikation nichts Neues

## 3. Gesamtprüfung

- [ ] 3.1 `tooling/docker.sh test` und `tooling/docker.sh lint`. Prüfung: beide grün. Kein neuer E2E-Test: Es gibt keine neue Seite
- [ ] 3.2 Mit dem Produktionsstand (`tooling/docker.sh dump-up`) die Aufgabe `unpaid-bills` starten, nachdem einem Mitglied mit Whitelist-Adresse die Berechtigung zugewiesen ist. Prüfung: In MailHog eine Mail, deren Anzahlen je Geschäftsjahr mit der Seite «Anstehende Rechnungen» übereinstimmen (Dump vom 30.12.2026: 37, 40 und 9), die Links öffnen die richtigen Seiten; danach `dump-stop`
