## ADDED Requirements

### Requirement: Wert des Anteilscheins
`GET /api/shares/{id}` und `GET /api/shares` SHALL zusätzlich `value` liefern: den Wert des Anteilscheins in CHF als Dezimalzahl in einem String mit zwei Nachkommastellen (z.B. `"250.00"`). Bestehende Felder, darunter `paid_date`, MUST unverändert bleiben.

#### Scenario: Anteilschein mit Wert
- **GIVEN** ein Anteilschein mit Wert 250 CHF
- **WHEN** er mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `value: "250.00"` und weiterhin `paid_date`

#### Scenario: Wert in der Liste
- **GIVEN** zwei Anteilscheine mit Wert 250 und 100.50 CHF
- **WHEN** `GET /api/shares?ids=…` abgerufen wird
- **THEN** tragen die Elemente von `items` `value` `"250.00"` bzw. `"100.50"`
