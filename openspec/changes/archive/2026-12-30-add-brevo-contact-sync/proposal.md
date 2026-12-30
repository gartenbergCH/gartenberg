# Proposal

## Why

Die Verteilerlisten bei Brevo gleicht heute das separate gartenberg-dashboard ab, anhand einer nächtlichen Kopie der Betriebsdaten. Das Dashboard wird schrittweise abgelöst; nach Kennzahlen, Arbeitseinsätzen und Tellidepot folgt der Kontaktsync. Die Grundlage für tägliche Aufgaben besteht seit dem Tellidepot.

## What Changes

- Neue tägliche Aufgabe «Brevo: Synchronisation» für die Brevo-Konten GartenBerg und Irene: Hauptbezüger, Nebenbezüger, Genossenschafter ohne Abo und (nur GartenBerg) Interessierte mit ausgelaufenem Abo. Kontakte ohne Liste werden gelöscht, geschützte Adressen ausgenommen.
- Neue tägliche Aufgabe «Brevo: Blockierte Kontakte melden».
- Neue Seite «Kontaktsync» im Adminmenü mit den blockierten Kontakten, wie im Dashboard.
- Neue Berechtigung «Kontaktsync ansehen und Meldungen erhalten»: Sie öffnet die Seite und bestimmt, wer Änderungsbericht und Meldung per Mail erhält.
- Listennummern und geschützte Adressen werden in der Datenverwaltung gepflegt, die API-Schlüssel kommen aus Umgebungsvariablen.
- Das Protokoll «Aufgabenläufe» in der Datenverwaltung zeigt neu zu jedem Lauf den Ablauf, wie die Logs der Batchjobs im Dashboard: welche Kontakte aufgenommen, geändert oder gelöscht und welche Personen gemeldet wurden. Statt Name und E-Mail-Adresse steht dort die Id des Mitglieds. Das gilt auch für die Tellidepot-Meldung.
- Jede Aufgabe lässt sich bei den «Aufgabenläufen» sofort starten, auch die Tellidepot-Meldung. Dafür gibt es die Berechtigung «Aufgaben starten».
- Die Fehlermail einer Aufgabe geht neu an Personen mit der Berechtigung «Fehlermeldungen der Aufgaben erhalten» statt an die allgemeine Kontaktadresse. Diese erhält sie nur noch, wenn niemand zugewiesen ist.
- Für den Abgleich gibt es dort zusätzlich eine Vorschau: Sie zeigt im Ablauf, was ein Lauf ändern würde, ohne etwas zu ändern.
- Ein neu erfasstes Brevo-Konto ist inaktiv. So lässt sich vor der Umstellung mit der Vorschau belegen, dass der neue Abgleich nach einem Lauf des Dashboards nichts mehr ändern würde.

Beide Aufgaben hängen am bestehenden stündlichen Cronjob, wie die Tellidepot-Meldung.

Abweichungen vom Dashboard (UC-003, UC-009, UC-010):

- Wer die Liste wechselt, etwa vom Hauptbezüger zum Genossenschafter ohne Abo, behält seinen Brevo-Kontakt. Das Dashboard löscht ihn und legt ihn neu an, womit Verlauf und möglicherweise auch eine Abmeldung verloren gehen.
- Jede Person gehört je Konto in höchstens eine der abgeglichenen Listen. Im Dashboard ist eine Überschneidung mit den Interessierten möglich; im Produktionsstand vom 28.12.2026 kommt sie nicht vor.
- Alle Listen eines Kontos werden geprüft, bevor etwas geändert wird. Fehlt eine, bleibt das ganze Konto unverändert, das andere läuft weiter.
- Ein Fehler bei einem einzelnen Kontakt hält die übrigen nicht mehr auf, und zwar in allen Listen.
- Ein Bericht je Lauf statt bis zu vier Mails.
- Ungültige geschützte Adressen werden beim Erfassen abgewiesen statt übergangen.
- Prüfung des Datenstands und Meldung an den externen Überwachungsdienst entfallen: Die Daten sind aktuell, Fehler meldet die Aufgabe selbst per Mail.

Nicht enthalten: einstellbarer Zeitpunkt, Aufheben von Blockierungen, Entfernen der Funktion im Dashboard (anderes Repository).

## Capabilities

### New Capabilities

- `brevo-contact-sync`: täglicher Abgleich der Verteilerlisten bei Brevo mit den Betriebsdaten, inklusive Einstellungen, Löschregeln, Bericht und Vorschau.
- `brevo-blocked-contacts`: Übersicht und tägliche Meldung der Kontakte, die bei Brevo blockiert sind.

### Modified Capabilities

- `scheduled-jobs`: Das Protokoll hält zusätzlich den Ablauf jedes Laufs fest, mit Ids statt Namen und E-Mail-Adressen. Aufgaben lassen sich in der Datenverwaltung starten und, wo angeboten, als Vorschau ausführen; dieselbe Aufgabe läuft nie zweimal gleichzeitig. Wer die Fehlermeldungen erhält, regelt eine Berechtigung.
- `tellidepot-chat`: Die tägliche Meldung hält im Ablauf fest, welche Mutationen sie wem gemeldet hat.

## Impact

- Code: `gartenberg/jobs/` (Ablauf), neues Paket `gartenberg/brevo/`, zwei Registrierungen in `gartenberg/scheduled.py`, Erweiterung von `run_jobs`, Seite mit Route, Menü- und Mail-Templates, Admin, Einstellungen. Die Empfängerauswahl des Tellidepots wird gemeinsam genutzt.
- Datenbank: drei Migrationen: das Protokoll (Ablauf, Vorschau, Sperre, Berechtigung), zwei Tabellen (Brevo-Konten, geschützte Adressen) mit Berechtigung und die Berechtigung für die Fehlermeldungen.
- Abhängigkeiten: keine neue, `requests` ist bereits gepinnt.
- Betrieb: zwei Umgebungsvariablen im Hosting. Keine Änderung an den Cronjobs. Nach der Einführung die beiden Aufgaben im Dashboard abschalten.
- Personendaten: Name und E-Mail-Adresse gehen wie bisher an Brevo, neu direkt vom Hosting aus. Wer die Berechtigung hat, sieht diese Angaben auf der Seite und in den Mails. Das Protokoll nennt nur Ids.
- Tests und Doku: Django-Tests, ein E2E-Test mit Brevo-Stub, `docs/e2e-testcases.md`, README.
