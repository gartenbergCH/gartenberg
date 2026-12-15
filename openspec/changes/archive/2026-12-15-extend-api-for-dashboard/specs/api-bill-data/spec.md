## ADDED Requirements

### Requirement: Rechnungsdatum und Mitglied
`GET /api/bills/{id}` SHALL zusätzlich `date` (Rechnungsdatum, `YYYY-MM-DD`) und `member_id` (Id des Mitglieds, dem die Rechnung gehört) liefern.

#### Scenario: Rechnung mit Datum
- **GIVEN** eine Rechnung vom 2026-11-02 eines Mitglieds
- **WHEN** sie mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `date: "2026-11-02"` und die `member_id` dieses Mitglieds
