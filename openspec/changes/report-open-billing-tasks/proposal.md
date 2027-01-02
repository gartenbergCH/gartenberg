# Proposal

## Why

Gemeldet werden heute nur Rechnungen, die seit 30 Tagen unbezahlt sind. Bleibt eine Rechnung schon vorher liegen, weil sie nicht erstellt, nicht veröffentlicht oder nicht per Mail angekündigt wurde, merkt es niemand, und sie wird auch nie als unbezahlt gemeldet.

## What Changes

- Die wöchentliche Mail zu unbezahlten Rechnungen wird zur Übersicht über alle offenen Punkte, in der Reihenfolge des Ablaufs:
  1. **Anstehende Rechnungen:** je Geschäftsjahr die Anzahl Mitglieder, für die noch eine Rechnung zu erstellen ist, über alle angelegten Geschäftsjahre
  2. **Unveröffentlichte Rechnungen:** Anzahl
  3. **Noch nicht per Mail angekündigte Rechnungen:** Anzahl
  4. **Unbezahlte Rechnungen:** wie bisher mit Angaben je Rechnung, ab 30 Tagen
- Die Punkte 1 bis 3 verlinken die Seite, auf der sie erledigt werden. Abschnitte ohne Fall fehlen; ohne jeden Fall geht keine Mail hinaus.
- Die Berechtigung heisst neu «Meldung zu Rechnungen erhalten». Bestehende Zuweisungen bleiben gültig.

Entschieden:

- Alle Geschäftsjahre zählen, auch vergangene. Im Produktionsstand vom 30.12.2026 stehen für 2024 37 und für 2025 40 Mitglieder an. Sie erscheinen jede Woche, bis die Rechnungen erstellt sind.
- Auch anstehende Rechnungen über CHF 0 zählen (2026: 9 Mitglieder). Die Anzahl entspricht so der Seite «Anstehende Rechnungen».

Annahmen:

- Die Punkte 1 bis 3 werden ohne Wartefrist gemeldet, also am nächsten Montag.
- Eine unveröffentlichte Rechnung zählt nur unter Punkt 2, obwohl die Seite «E-Mails für Rechnungen senden» sie ebenfalls aufführt: Das Mitglied sähe sie noch nicht, zuerst ist sie zu veröffentlichen.

Nicht enthalten: Rechnungen automatisch erstellen, veröffentlichen oder ankündigen; einzelne Einträge als erledigt markieren; Änderungen an den Seiten von juntagrico-billing.

## Capabilities

### New Capabilities

Keine.

### Modified Capabilities

- `unpaid-items-reports`: Die Meldung der Rechnungen umfasst zusätzlich anstehende, unveröffentlichte und nicht angekündigte; neuer Name der Berechtigung, Protokoll mit allen vier Punkten.
- `scheduled-jobs`: Ein Szenario nennt die Meldung der Rechnungen mit ihrem neuen Namen.

## Impact

- Code: `gartenberg/reports/`, Mail-Template, Bezeichnung in `gartenberg/scheduled.py` und `gartenberg/models.py`.
- Datenbank: eine Migration für die Bezeichnung der Berechtigung, keine Änderung am Schema.
- Betrieb: keine neue Zuweisung nötig. Die erste Mail enthält die Altlasten aus 2024 und 2025.
- Doku: README.
- Keine neue Abhängigkeit, keine Änderung an juntagrico oder juntagrico-billing.
