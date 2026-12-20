## ADDED Requirements

### Requirement: Paketname des Bestandteil-Typs
Das Objekt `type` jedes Eintrags von `parts` SHALL das Feld `bundle_name` enthalten: den Namen des Abo-Pakets, zu dem der Typ gehört, `""` ohne Paketname. Das Feld ist additiv, bestehende Felder bleiben unverändert.

#### Scenario: Paketname unterscheidet sich vom Typnamen
- **GIVEN** ein Bestandteil des Typs «1 Einsatz» im Paket «Einsatz nachholen»
- **WHEN** das Abo abgerufen wird
- **THEN** ist `type.name` `1 Einsatz` und `type.bundle_name` `Einsatz nachholen`

#### Scenario: Typ ohne Paketname
- **GIVEN** ein Bestandteil, dessen Typ zu einem Paket ohne Namen gehört
- **WHEN** das Abo abgerufen wird
- **THEN** ist `type.bundle_name` `""`
