## ADDED Requirements

### Requirement: Soll und Probetage am Bestandteil-Typ
Der Typ eines Bestandteils (`parts[].type`) SHALL zusätzlich `required_assignments` (Soll-Einsätze pro Jahr, Zahl) und `trial_days` (Probetage, `0` ohne Probe) liefern. Bestehende Felder MUST unverändert bleiben.

#### Scenario: Regulärer und Probe-Typ
- **GIVEN** ein Abo mit Typ «Ganz» (8 Einsätze, keine Probe) und Probe-Typ (2 Einsätze, 30 Probetage)
- **WHEN** das Abo abgerufen wird
- **THEN** tragen die Typen `required_assignments` 8.0 bzw. 2.0 und `trial_days` 0 bzw. 30
