# Proposal

## Why

Im Produktionsstand vom 13.12.2026 hat die Zuweisung #5503 (Job 3078 «Aktionstag») den Wert -2. Sie wurde im Admin
eingetragen. Wahrscheinlich ist ein Tippfehler die Ursache. Das Feld «Wert» (`Assignment.amount`, FloatField in
juntagrico 2.1.2) hat dort weder Mindest- noch Höchstwert. Damit verfälscht ein einzelner Tippfehler die Einsatzbilanz
eines Mitglieds. GartenBerg braucht im Admin weder negative Werte noch 0 noch Werte über 10.

## What Changes

- Das Feld «Wert» einer Zuweisung wird in allen Admin-Eingabemasken validiert: Erlaubt sind Zahlen grösser als 0 und
  höchstens 10. Dezimalwerte wie 0.5 bleiben erlaubt. Ausserhalb dieses Bereichs wird das Speichern mit einer
  Fehlermeldung am Feld abgelehnt.
- Die Validierung gilt in:
  - der Admin-Maske «Einsätze» (Zuweisung einzeln),
  - dem Inline «Einsätze» am Job (RecuringJob),
  - dem Inline «Einsätze» am EinzelJob (OneTimeJob).
- Bestehende Zuweisungen, deren Wert beim Speichern nicht geändert wird, werden nicht geprüft. So lassen sich abgesagte
  Jobs (juntagrico setzt deren Zuweisungen auf 0) und Altdaten weiter im Admin bearbeiten.
- Ausserhalb des Admins ändert sich nichts. Die Selbstanmeldung (Wert = Multiplikator des Jobs), das Absagen (Wert 0)
  und juntagrico-assignment-request bleiben unverändert.
- Keine Datenkorrektur in dieser Änderung. #5503 wird von Hand im Admin von -2 auf 2 gesetzt.

## Capabilities

### New Capabilities
- `assignment-admin`: GartenBerg-Regeln für das Erfassen und Bearbeiten von Zuweisungen (Einsätzen) im Admin, zunächst
  der erlaubte Wertebereich des Feldes «Wert».

### Modified Capabilities
<!-- keine -->

## Impact

- Code: neue Admin-Anpassung in `gartenberg` (Formular plus Einhängen in die bei juntagrico registrierten Admins von
  `Assignment`, `RecuringJob` und `OneTimeJob`). Die juntagrico-Pakete werden nicht gepatcht.
- Keine Migration, kein Modell-Change, keine API-Änderung.
- Tests: neue Django-Tests in `gartenberg/tests/`.
- Benutzer: Admins und Koordinatoren mit `can_modify_assignments` sehen bei ungültigen Werten eine Fehlermeldung.
