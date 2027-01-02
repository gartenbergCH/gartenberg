# Juntagrico für GartenBerg

Anpassungen rund um [juntagrico](https://juntagrico.org/) für die Genossenschaft GartenBerg, gehostet bei
juntagrico.science. Das genaue Verhalten der eigenen Funktionen steht in den Spezifikationen unter
[`openspec/specs/`](openspec/specs), Einrichtung und Störungen in [docs/betrieb.md](docs/betrieb.md).

## Konfiguration

Alles in `gartenberg/settings.py`:

* **Plugins:** Billing und Assignment Request; die SQL-Konsole (juntagrico-pg) ist installiert, aber
  [deaktiviert](docs/betrieb.md#sql-konsole).
* **Organisation:** Name, Adresse, Bankverbindung, Kontakt, Links zu Betriebsreglement, Statuten und FAQ, Logo.
* **Regeln:** Preis pro Anteilschein, Geschäftsjahr und Kündigungsfristen, keine Selbstabmeldung von Einsätzen,
  Beitrittserklärung ohne zusätzlichen Anteilschein und ohne Jahresbeitrag.
* **Mitglieder sehen ihre Rechnungen** im Benutzermenü (`BILLS_USERMENU`).
* **Depotlisten:** eigene Listen je Produkt (`gartenberg/depot_lists.py`), nur von Hand erzeugt.
* **Impersonate** nur für die Gruppe «impersonators» und nur gegenüber Konten ohne Rechte.
* **Login-Schutz:** IP-Sperre nach 5 Fehlversuchen (django-axes). Passwörter brauchen mindestens 12 Zeichen; wer sich mit einem
  schwächeren anmeldet, auch mit dem zugeschickten, muss es sofort ändern.

## Angepasste Seiten

| Seite | Anpassung |
| --- | --- |
| Anmeldung | Hinweis auf die Probe-Mitgliedschaft |
| Startdatum des Abos | Hinweis, dass ein Start zum nächsten Monat möglich ist |
| Arbeitseinsätze (Verwaltung) | Knopf «E-Mails unter 100 % kopieren» |
| Abos (Verwaltung) | Knopf «Export als CSV» |
| Aktive und gekündigte Anteilscheine | Spalte «Ausgeliehen»; bei den aktiven auch «Mitgliedschaftsjahre» |
| Rundmail | Empfängerauswahl nach Abokategorie |
| Adminmenü | Einträge für die neuen Seiten |
| Mail-Signatur | Nur Fusszeile und Webseite |
| Datenverwaltung: Anteilschein | Checkbox «Ausgeliehen» |
| Datenverwaltung: Abo-Typ | Zuordnung zur Produktgrösse auf den Depotlisten |
| Datenverwaltung: Zuweisung | Wert muss grösser als 0 und höchstens 10 sein |
| Datenverwaltung: Rechnung | Betrag schreibgeschützt, ergibt sich aus den Positionen |

## Neue Funktionen

* **Einsatz-Teilnehmerliste:** künftige Einsätze mit den eingeschriebenen Personen.
* **Nachholen:** Abos, die Einsätze aus dem Vorjahr nachholen müssen, mit Stand und Erfassung.
* **Jahresvergleich:** ausgeschriebene und belegte Einsätze zweier Jahre je Monat.
* **Verfrüht:** Einsätze, die vor dem Abobeginn geleistet wurden und deshalb nicht zählen; tägliche Mail, bis der Nachtrag
  bestätigt ist.
* **Kennzahlen:** Jahreskennzahlen sowie Verlauf von Abos und Anteilscheinen.
* **Tellidepot:** Abgleich des WhatsApp-Chats mit den Mitgliedern des Depots; tägliche Mail bei offenen Mutationen.
* **Kontaktsync:** täglicher Abgleich der Brevo-Verteilerlisten, Anzeige und Meldung blockierter Kontakte.
* **Meldungen:** tägliche Mails zu Ersteinschreibungen, nicht gepinnten Einsätzen und inkonsistenten Abos, wöchentliche zu
  unbezahlten Anteilscheinen, zu offenen Punkten bei Rechnungen (anstehend, unveröffentlicht, nicht angekündigt, unbezahlt)
  und zum fehlenden laufenden Geschäftsjahr, monatliche zur Besetzung der Ernteverteilung. Ohne Anlass keine Mail.
* **Prozesse:** mehrstufige Abläufe zu Mitgliedern, Abos und Anteilscheinen mit Schritten, Fälligkeiten und Zuweisung;
  sie starten stündlich von selbst. Übersicht, Ansicht je Prozess und Ablaufdiagramme. Tägliche Mail zu neuen, fälligen und
  hinfälligen; beendete werden nach 24 Monaten gelöscht. Noch ist keine Prozessart definiert, ausser dem Beispielprozess
  der Demo.
* **Mails der Prozesse:** direkt aus einem Schritt an das Mitglied, aus «Mailvorlagen der Prozesse» in der Datenverwaltung mit
  grafischem Editor, Variablen und Beilagen; vor dem Versand anpassbar.
* **Aufgabenläufe:** stündliche, tägliche, wöchentliche und monatliche Aufgaben mit Protokoll, Fehlermail, Start von Hand und
  Vorschau.
* **Mail-Protokolle:** versendete Rundmails sowie alle Mails an «Beobachtete E-Mail-Adressen».
* **API:** nur lesend, mit festem Token, für Abos, Anteilscheine, Rechnungen, Mitglieder und Depotänderungen.
  Beschreibung unter `/api/openapi.json`.

## Neue Berechtigungen

Zuweisbar in der Datenverwaltung am Benutzer oder über eine Gruppe. Mails gehen nur an Personen mit ausdrücklicher Zuweisung,
auch bei Superusern.

| Berechtigung | Wirkung |
| --- | --- |
| Kennzahlen ansehen (`view_key_figures`) | Seiten unter «Kennzahlen» |
| Tellidepot verwalten (`manage_tellidepot`) | Seite «Tellidepot» und tägliche Mail |
| Kontaktsync ansehen und Meldungen erhalten (`view_contact_sync`) | Seite «Kontaktsync» und Mails dazu |
| Prozesse bearbeiten (`manage_processes`) | Seiten unter «Prozesse»; macht zuweisbar. Auch Superuser brauchen eine ausdrückliche Zuweisung |
| Meldung nicht zugewiesener Prozesse erhalten (`receive_unassigned_processes`) | tägliche Mail zu Prozessen ohne zuständige Person; die Links darin brauchen «Prozesse bearbeiten» |
| Mailvorlagen der Prozesse ansehen, ändern, löschen (`view_`, `change_`, `delete_processmailtemplate`) | Vorlagen samt Beilagen in der Datenverwaltung |
| Meldung verfrühter Arbeitseinsätze erhalten (`receive_early_assignments`) | nur die Mail; die Seite braucht das Recht, Arbeitseinsätze anzusehen |
| Meldung von Ersteinschreibungen erhalten (`receive_first_signups`) | tägliche Mail |
| Meldung nicht gepinnter Einsätze erhalten (`receive_unpinned_jobs`) | tägliche Mail |
| Meldung inkonsistenter Abos erhalten (`receive_inconsistent_subscriptions`) | tägliche Mail |
| Meldung unbezahlter Anteilscheine erhalten (`receive_unpaid_shares`) | wöchentliche Mail |
| Meldung zu Rechnungen erhalten (`receive_unpaid_bills`) | wöchentliche Mail |
| Meldung eines fehlenden Geschäftsjahrs erhalten (`receive_missing_business_year`) | wöchentliche Mail |
| Meldung zur Besetzung der Ernteverteilung erhalten (`receive_distribution_staffing`) | monatliche Mail |
| Aufgabenläufe ansehen (`view_jobrun`) | Protokoll der wiederkehrenden Aufgaben |
| Aufgaben starten (`run_jobs`) | «Jetzt ausführen» und «Vorschau», zusätzlich zu `view_jobrun` |
| Fehlermeldungen der Aufgaben erhalten (`receive_job_failures`) | Mail bei fehlgeschlagener Aufgabe |

Die Links in den Mails zu nicht gepinnten Einsätzen, Abos, Anteilscheinen und unbezahlten Rechnungen führen in die
Datenverwaltung und brauchen das Recht, den jeweiligen Eintrag anzusehen; jener zum fehlenden Geschäftsjahr das Recht,
Geschäftsjahre hinzuzufügen; jene zu anstehenden, unveröffentlichten und nicht angekündigten Rechnungen das Recht für die
Buchhaltung (`is_book_keeper`).

Die übrigen Seiten verwenden die bestehenden Rechte von juntagrico.

## Entwicklung

Braucht nur Docker. Alle Befehle stehen in [AGENTS.md](AGENTS.md#tooling), die wichtigsten:

```
tooling/docker.sh demo      # Demodaten: http://localhost:8000 (test/karotten-demo), Mails auf :8025
tooling/docker.sh dump-up   # Produktionsstand, holt bei Bedarf den neuesten Dump (ssh)
tooling/docker.sh test      # Django-Tests
tooling/docker.sh e2e       # Playwright-Tests
```

**Release:** in GitHub Actions den Workflow «Release» starten und `patch`, `minor` oder `major` wählen. Der Text entsteht aus den
Conventional Commits; Vorschau mit `tooling/release-notes.sh`.
