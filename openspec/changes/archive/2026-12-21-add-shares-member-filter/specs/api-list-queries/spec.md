## MODIFIED Requirements

### Requirement: Filter für Anteilscheine
`GET /api/shares` SHALL die Filter `cancelled_since` (Anteilscheine mit Kündigungsdatum `cancelled_date` am oder nach dem Datum), `not_paid_back_before` (Anteilscheine, deren Rückzahlungsdatum `payback_date` leer ist oder am oder nach dem Datum liegt) und `member_id` (Anteilscheine dieses Mitglieds, auch gekündigte und zurückbezahlte) unterstützen. `not_paid_back_before` und `member_id` zählen als Filter im Sinne der Filterpflicht.

#### Scenario: Gekündigte Anteilscheine
- **GIVEN** ein am 2026-11-10 gekündigter, ein früher gekündigter und ein nicht gekündigter Anteilschein
- **WHEN** `/api/shares?cancelled_since=2026-11-01` abgerufen wird
- **THEN** enthält die Liste nur den am 2026-11-10 gekündigten Anteilschein

#### Scenario: Noch nicht zurückbezahlte Anteilscheine
- **GIVEN** ein Anteilschein ohne Rückzahlung, einer mit Rückzahlung am 2026-12-31 und einer mit Rückzahlung am 2026-06-30
- **WHEN** `/api/shares?not_paid_back_before=2026-12-01` abgerufen wird
- **THEN** enthält die Liste die ersten beiden Anteilscheine und nicht den dritten

#### Scenario: Anteilscheine eines Mitglieds
- **GIVEN** zwei Anteilscheine eines Mitglieds (einer davon zurückbezahlt) und ein Anteilschein eines anderen Mitglieds
- **WHEN** `/api/shares?member_id=<Id des Mitglieds>` abgerufen wird
- **THEN** enthält die Liste beide Anteilscheine dieses Mitglieds und `count` ist `2`

#### Scenario: Mitglied ohne Anteilscheine
- **WHEN** `/api/shares?member_id=<Id eines Mitglieds ohne Anteilschein oder einer unbekannten Id>` abgerufen wird
- **THEN** antwortet die API mit `200`, `items` ist leer und `count` ist `0`

#### Scenario: Kombination mit anderen Filtern
- **GIVEN** zwei Anteilscheine eines Mitglieds, einer am 2026-11-10 gekündigt
- **WHEN** `/api/shares?member_id=<Id>&cancelled_since=2026-11-01` abgerufen wird
- **THEN** enthält die Liste nur den gekündigten Anteilschein dieses Mitglieds

#### Scenario: Ungültige Mitglieds-Id
- **WHEN** `/api/shares?member_id=abc` abgerufen wird
- **THEN** antwortet die API mit `422`
