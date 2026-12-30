# Spec Delta

## ADDED Requirements

### Requirement: Ablauf der Meldung
Die tägliche Meldung SHALL im Ablauf des Protokolls jede offene Mutation mit Status und Id des Mitglieds festhalten, dazu die Ids der Mitglieder, an die sie ging. Bei einem gelöschten Mitglied MUST die Id des Chat-Eintrags dastehen.

#### Scenario: Gemeldete Mutationen
- **GIVEN** eine Person ist einzutragen und eine auszutragen, und Anna hat die Berechtigung
- **WHEN** die tägliche Meldung läuft
- **THEN** nennt der Ablauf die Ids beider Personen mit ihrem Status und die Id von Anna als Empfängerin

#### Scenario: Gelöschtes Mitglied
- **GIVEN** eine eingetragene Person wurde in der Datenverwaltung gelöscht
- **WHEN** die tägliche Meldung läuft
- **THEN** nennt der Ablauf die Id ihres Chat-Eintrags, ohne Namen

#### Scenario: Niemand zugewiesen
- **WHEN** offene Mutationen bestehen und niemandem die Berechtigung zugewiesen ist
- **THEN** nennt der Ablauf die Mutationen und dass Empfänger fehlen
