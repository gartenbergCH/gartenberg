## MODIFIED Requirements

### Requirement: Basisdaten des Anteilscheins
`GET /api/shares/{id}` SHALL zusätzlich `notes` (Notizen, leer als `""`) und `member` (haltendes Mitglied) liefern. `member` MUST ein Objekt mit `id`, `first_name`, `last_name`, `email`, `addr_street`, `addr_zipcode`, `addr_location` und `iban` sein.

#### Scenario: Anteilschein mit Notiz
- **GIVEN** ein Anteilschein mit Notiz, gehalten von einem Mitglied
- **WHEN** er mit gültigem Token abgerufen wird
- **THEN** enthält die Antwort `200` `notes` und `member` mit `id`, `first_name`, `last_name`, `email`, `addr_street`, `addr_zipcode`, `addr_location`, `iban`

#### Scenario: Anteilschein ohne Notiz
- **GIVEN** ein Anteilschein ohne Notiz
- **WHEN** er abgerufen wird
- **THEN** ist `notes` `""`

## ADDED Requirements

### Requirement: Adresse des Mitglieds am Anteilschein
`GET /api/shares/{id}` und `GET /api/shares` SHALL im Objekt `member` die Felder `addr_street` (Strasse), `addr_zipcode` (PLZ) und `addr_location` (Ort) liefern, jeweils als String genau so wie in juntagrico erfasst (ohne Umformatierung, Kürzung oder Prüfung). Ist ein Wert nicht erfasst, MUST er `""` sein. Die Felder MUST nur mit gültigem Token abrufbar sein.

#### Scenario: Mitglied mit Adresse
- **GIVEN** ein Anteilschein, dessen Mitglied die Adresse «Musterweg 7», «5000», «Aarau» erfasst hat
- **WHEN** er mit gültigem Token abgerufen wird
- **THEN** enthält `member` `addr_street` `"Musterweg 7"`, `addr_zipcode` `"5000"`, `addr_location` `"Aarau"` und weiterhin `iban`

#### Scenario: Adresse in der Liste
- **GIVEN** zwei Anteilscheine von Mitgliedern mit unterschiedlicher Adresse
- **WHEN** `GET /api/shares?ids=…` abgerufen wird
- **THEN** trägt `member` jedes Elements von `items` die Adresse des jeweiligen Mitglieds

#### Scenario: Adresse nicht erfasst
- **GIVEN** ein Anteilschein, dessen Mitglied einen leeren Adresswert hat
- **WHEN** er abgerufen wird
- **THEN** ist der entsprechende Wert in `member` `""`

#### Scenario: Ohne Token
- **WHEN** `GET /api/shares/{id}` ohne gültiges Token aufgerufen wird
- **THEN** antwortet die API mit `401` und die Antwort enthält keine Adresse

### Requirement: Datensparsamkeit beim Mitglied des Anteilscheins
`member` im Anteilschein SHALL keine Bemerkungen zum Mitglied (`notes`) enthalten. Rechnungen und die Work-History SHALL die Adressfelder des Mitglieds nicht erhalten.

#### Scenario: Keine Bemerkungen und keine Adresse in anderen Endpunkten
- **GIVEN** ein Mitglied mit Adresse und Bemerkungen, das Anteilschein und Rechnung hat
- **WHEN** Anteilschein, Rechnung und `work-history` abgerufen werden
- **THEN** enthält `member` im Anteilschein kein `notes`, und Rechnung sowie `work-history` enthalten keine Adressfelder
