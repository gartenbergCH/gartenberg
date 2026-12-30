# Proposal

## Why

Leistet ein Mitglied einen Arbeitseinsatz, bevor sein Abo beginnt, rechnet juntagrico ihn keinem Abo an. Der Einsatz muss von Hand nachgetragen werden, sonst geht er verloren. Diese Fälle zeigt und meldet heute das separate gartenberg-dashboard anhand einer nächtlichen Kopie der Betriebsdaten. Das Dashboard wird schrittweise abgelöst; nach Tellidepot und Kontaktsync folgen die verfrühten Arbeitseinsätze.

## What Changes

- Neuer Menüpunkt «Verfrüht» unter «Arbeitseinsätze»: alle verfrühten Arbeitseinsätze mit Person, Einsatz, Wert, Abobeginn, Status und Link auf den Einsatz in der Datenverwaltung.
- «Nachtrag bestätigen» je Einsatz hält Zeitpunkt und Person fest. Der Einsatz bleibt als «Nachgetragen» sichtbar und wird nicht mehr gemeldet.
- Tägliche Mail mit den offenen Einsätzen, solange es welche gibt.
- Neue Berechtigung «Meldung verfrühter Arbeitseinsätze erhalten». Sie bestimmt allein, wer die Mail erhält, zugewiesen am Benutzer oder über eine Gruppe. Superuser ohne Zuweisung erhalten keine.
- Seite und Bestätigen verwenden die bestehenden Rechte für Arbeitseinsätze (ansehen oder ändern bzw. ändern).

Abweichungen vom Dashboard (UC-013, UC-009):

- Massgebend sind die aktuellen Daten statt der nächtlichen Kopie. Datenstand und Warnung vor veralteten Daten entfallen.
- Empfänger ergeben sich aus der Berechtigung statt aus einer hinterlegten Adresse.
- Wird ein Einsatz gelöscht, verschwindet auch seine Bestätigung.

Nicht enthalten: automatisches Nachtragen, Zurücknehmen einer Bestätigung, Import der Bestätigungen aus dem Dashboard (am 30.12.2026 gibt es insgesamt 3 verfrühte Einsätze, sie werden einmal von Hand bestätigt), Entfernen der Funktion im Dashboard (anderes Repository).

## Capabilities

### New Capabilities

- `early-assignments`: Übersicht, Bestätigung und tägliche Meldung der Arbeitseinsätze, die vor Abobeginn geleistet und deshalb keinem Abo angerechnet wurden.

### Modified Capabilities

Keine. Ausführung, Protokoll und Fehlermail der Aufgabe regelt `scheduled-jobs` unverändert.

## Impact

- Code: neues Modul `gartenberg/early_assignments.py`, Templates für Seite und Mail, Menü-Override, zwei Routen, Registrierung in `gartenberg/scheduled.py`. Der Mailversand an Zugewiesene, heute dreifach vorhanden, wird zu einer gemeinsamen Funktion in `gartenberg/jobs/recipients.py`.
- Datenbank: eine Migration mit einer Tabelle für die Bestätigungen und der Berechtigung.
- Betrieb: nach dem Deployment Berechtigung zuweisen, bereits nachgetragene Einsätze bestätigen und die Meldung im Dashboard abschalten.
- Personendaten: Die Mail enthält Namen und Einsätze. Das Protokoll nennt nur Ids.
- Tests und Doku: Django-Tests, ein E2E-Test, `docs/e2e-testcases.md`, README.
- Keine neue Abhängigkeit, keine Änderung an der API oder an juntagrico.
