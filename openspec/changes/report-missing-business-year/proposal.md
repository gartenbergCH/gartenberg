# Proposal

## Why

Rechnungen lassen sich nur für ein angelegtes Geschäftsjahr erstellen, und dieses muss jedes Jahr jemand von Hand in der Datenverwaltung erfassen. Geht das vergessen, fällt es erst beim nächsten Rechnungslauf auf. Die für Finanzen zuständigen Personen sollen wie bei den unbezahlten Rechnungen eine Meldung erhalten.

## What Changes

- Neue wöchentliche Meldung, montags ab 6 Uhr, solange kein Geschäftsjahr das heutige Datum abdeckt. Sie nennt den erwarteten Zeitraum und verlinkt das Formular zum Anlegen.
- Neue Berechtigung «Meldung eines fehlenden Geschäftsjahrs erhalten». Die Mail geht nur an Personen, denen sie am Benutzer oder über eine Gruppe zugewiesen ist; Superuser ohne Zuweisung erhalten keine.
- Ist das Geschäftsjahr angelegt, geht keine Mail hinaus.

Annahmen:

- Wöchentlich wie die unbezahlten Rechnungen. Nach dem Jahreswechsel kommt die erste Meldung also am ersten Montag im Januar.
- Gemeldet wird erst, wenn das laufende Jahr fehlt, nicht schon vorher das kommende.

Nicht enthalten: automatisches Anlegen des Geschäftsjahrs, Hinweis auf einer Seite, Prüfung von Lücken in früheren Jahren.

## Capabilities

### New Capabilities

- `business-year-report`: Meldung, solange das laufende Geschäftsjahr für die Rechnungen fehlt.

### Modified Capabilities

Keine. Rhythmus, Empfänger und Protokoll regelt `scheduled-jobs` bereits für alle Meldungen.

## Impact

- Code: ein Modul in `gartenberg/reports/`, ein Mail-Template, Registrierung in `gartenberg/scheduled.py`.
- Datenbank: eine Migration mit der Berechtigung, keine Änderung am Schema.
- Betrieb: nach dem Deployment die Berechtigung zuweisen.
- Doku: README.
- Keine neue Abhängigkeit, keine Änderung an juntagrico oder juntagrico-billing.
