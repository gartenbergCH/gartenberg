# assignment-admin Specification

## Purpose

Regeln von GartenBerg für das Erfassen und Bearbeiten von Zuweisungen (Einsätzen) im Admin. Sie schützen die
Einsatzbilanz der Mitglieder vor Eingabefehlern.

## Requirements

### Requirement: Wert einer Zuweisung im Admin liegt zwischen 0 (exklusiv) und 10
Wird eine Zuweisung im Admin neu erfasst oder ihr Feld «Wert» geändert, SHALL das System den Wert nur annehmen, wenn er
grösser als 0 und höchstens 10 ist. Dezimalwerte sind erlaubt. Ein Wert ausserhalb dieses Bereichs MUST das Speichern
verhindern, mit einer Fehlermeldung am Feld «Wert». Dabei wird nichts gespeichert, auch nicht andere Änderungen in
derselben Maske.

#### Scenario: Gültiger ganzzahliger Wert
- **WHEN** ein Admin eine neue Zuweisung mit Wert 2 speichert
- **THEN** wird die Zuweisung mit Wert 2 gespeichert

#### Scenario: Gültiger Dezimalwert
- **WHEN** ein Admin eine neue Zuweisung mit Wert 0.5 speichert
- **THEN** wird die Zuweisung mit Wert 0.5 gespeichert

#### Scenario: Obergrenze ist erlaubt
- **WHEN** ein Admin eine neue Zuweisung mit Wert 10 speichert
- **THEN** wird die Zuweisung mit Wert 10 gespeichert

#### Scenario: Negativer Wert wird abgelehnt
- **WHEN** ein Admin eine neue Zuweisung mit Wert -2 speichert
- **THEN** wird nichts gespeichert
- **AND** am Feld «Wert» erscheint eine Fehlermeldung, die den erlaubten Bereich nennt

#### Scenario: Wert 0 wird abgelehnt
- **WHEN** ein Admin eine neue Zuweisung mit Wert 0 speichert
- **THEN** wird nichts gespeichert
- **AND** am Feld «Wert» erscheint eine Fehlermeldung

#### Scenario: Wert über 10 wird abgelehnt
- **WHEN** ein Admin den Wert einer bestehenden Zuweisung auf 11 ändert und speichert
- **THEN** behält die Zuweisung ihren bisherigen Wert
- **AND** am Feld «Wert» erscheint eine Fehlermeldung

### Requirement: Validierung gilt in allen Admin-Masken für Zuweisungen
Die Regel zum Wertebereich SHALL in jeder Admin-Maske gelten, in der der Wert einer Zuweisung erfasst werden kann: in
der Maske der einzelnen Zuweisung, im Zuweisungs-Inline am Job und im Zuweisungs-Inline am EinzelJob. Sie gilt für
Admins und für Koordinatoren mit Berechtigung zum Bearbeiten von Zuweisungen.

#### Scenario: Inline am Job
- **WHEN** ein Admin am Job eine Zuweisung mit Wert -2 hinzufügt und den Job speichert
- **THEN** wird weder der Job noch eine Zuweisung gespeichert
- **AND** die betroffene Zeile im Inline zeigt eine Fehlermeldung am Feld «Wert»

#### Scenario: Inline am EinzelJob
- **WHEN** ein Admin am EinzelJob eine Zuweisung mit Wert 0 hinzufügt und den EinzelJob speichert
- **THEN** wird keine Zuweisung gespeichert
- **AND** die betroffene Zeile im Inline zeigt eine Fehlermeldung am Feld «Wert»

#### Scenario: Einzelne Zuweisung
- **WHEN** ein Admin in der Maske «Einsätze» eine Zuweisung mit Wert 15 speichert
- **THEN** wird nichts gespeichert
- **AND** am Feld «Wert» erscheint eine Fehlermeldung

### Requirement: Unveränderte bestehende Werte werden nicht geprüft
Bei einer bestehenden Zuweisung, deren «Wert» beim Speichern nicht geändert wurde, SHALL das System den Wert nicht
prüfen. So lassen sich abgesagte Jobs, deren Zuweisungen juntagrico auf 0 setzt, und Altdaten weiter im Admin
bearbeiten.

#### Scenario: Abgesagter Job mit Zuweisungen mit Wert 0
- **GIVEN** ein abgesagter Job hat Zuweisungen mit Wert 0
- **WHEN** ein Admin die Beschreibung des Jobs ändert und speichert, ohne die Zuweisungen zu ändern
- **THEN** wird der Job gespeichert
- **AND** die Zuweisungen behalten den Wert 0

#### Scenario: Korrektur eines ungültigen Altwerts
- **GIVEN** eine bestehende Zuweisung hat den Wert -2
- **WHEN** ein Admin den Wert auf 2 ändert und speichert
- **THEN** wird die Zuweisung mit Wert 2 gespeichert

### Requirement: Wertvergabe ausserhalb des Admins bleibt unverändert
Die Regel zum Wertebereich SHALL nur im Admin gelten. Werte, die das System selbst setzt, MUST unverändert bleiben:
bei der Selbstanmeldung der Multiplikator des Jobs, beim Absagen eines Jobs 0, und beim Bestätigen einer
Einsatzanfrage (juntagrico-assignment-request) deren Wert.

#### Scenario: Absagen eines Jobs
- **WHEN** ein Job mit Zuweisungen abgesagt wird
- **THEN** setzt das System die Werte der Zuweisungen weiterhin auf 0, ohne Fehlermeldung
