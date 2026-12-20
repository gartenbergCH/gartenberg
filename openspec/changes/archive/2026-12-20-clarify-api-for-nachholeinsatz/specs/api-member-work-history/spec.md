# Spec Delta

## ADDED Requirements

### Requirement: Künftige und nicht aktivierte Abos und Bestandteile
`GET /api/members/{id}/work-history` SHALL Abos und Bestandteile unabhängig von ihren Daten liefern, auch solche, die erst in der Zukunft beginnen oder noch nicht aktiviert sind (`activation_date` `null`). Eine Datumsfilterung MUST NOT stattfinden. Die Bestandteile eines Abos MUST nach `activation_date` aufsteigend sortiert sein, nicht aktivierte zuletzt, dann nach Id.

#### Scenario: Abo für das Folgejahr ohne Aktivierung
- **GIVEN** ein Abo des Mitglieds mit `start_date` am 1.1. des Folgejahrs, ohne Aktivierungsdatum, mit einem Bestandteil «Einsatz nachholen» ohne Daten
- **WHEN** die Historie des Mitglieds abgerufen wird
- **THEN** enthält `subscriptions` das Abo und `parts` den Bestandteil mit `activation_date: null` und `deactivation_date: null`

#### Scenario: Zukünftiger Bestandteil in laufendem Abo
- **GIVEN** ein aktives Abo mit einem Bestandteil «Einsatz nachholen», `activation_date` 1.1. und `deactivation_date` 31.12. des Folgejahrs
- **WHEN** die Historie abgerufen wird
- **THEN** enthält `parts` den Bestandteil mit beiden Daten, hinter den bereits aktivierten Bestandteilen

### Requirement: Zeitraum eines Bestandteils in der OpenAPI-Beschreibung
Die OpenAPI-Spezifikation SHALL beschreiben, dass ein Bestandteil nur `activation_date` und `deactivation_date` als eigene Zeitraumdaten hat. Beginn MUST als `parts[].activation_date`, sonst `start_date` des Abos beschrieben sein; Ende als `parts[].deactivation_date`, sonst `deactivation_date` des Abos, sonst `end_date` des Abos, sonst offen.

#### Scenario: Ableitung beschrieben
- **WHEN** die OpenAPI-Spezifikation abgerufen wird
- **THEN** nennen die Beschreibungen von `parts` und der Abo-Daten die Ableitungsregel und dass ein fehlendes Ende «offen» heisst

### Requirement: Abo-Wunschdaten und keine Bestandteil-Zeitraumfelder
`start_date` und `end_date` des Abos MUST in der OpenAPI-Spezifikation als Wunschdaten beschrieben sein, `end_date` als nur bei Kündigung gesetzt. Die API MUST am Bestandteil keine Felder `start_date`/`end_date` liefern.

#### Scenario: Keine erfundenen Felder
- **WHEN** ein Bestandteil abgerufen wird
- **THEN** enthält er nur `type`, `activation_date`, `cancellation_date` und `deactivation_date`
