# Proposal

## Why

In der Excel-Auszahlungsliste des Dashboards (UC-018 A5 / BR-004, FR-123) sind Adresse, PLZ und Ort leer, weil `member` an Anteilscheinen (`MemberBankOut`) nur `id`, Namen, `email` und `iban` enthält. Die Anforderung des Abnehmers (`API-ANFORDERUNG-auszahlungsliste-adresse.md`) wird hier umgesetzt und danach entfernt. Das Dashboard liest die Felder bereits aus `member`; eine Änderung dort ist nicht nötig.

## What Changes

Rein additiv und schreibgeschützt: drei neue Felder, kein neuer Endpunkt, keine Migration.

- **Anteilschein** (`GET /api/shares/{id}` und `GET /api/shares`): das Objekt `member` erhält zusätzlich `addr_street`, `addr_zipcode` und `addr_location` (Strings, Namen und Typen wie im Hauptbezüger der Abos; `""`, wenn nicht erfasst).

### Abweichungen von der Anforderung

- **Kein `MemberDetailOut` plus `iban`:** Die Anforderung nennt das als Alternative. `MemberDetailOut` enthält auch `notes` (Bemerkungen zum Mitglied), die der Abnehmer nicht braucht. Es wird deshalb nur `MemberBankOut` um die drei Adressfelder erweitert (Datensparsamkeit).
- **Nur Anteilscheine:** Rechnungen, Hauptbezüger der Abos (hat die Adresse bereits) und `work-history` bleiben unverändert.
- Die IBAN-Frage der Anforderung (Berechtigung) ist erledigt: die IBAN wird seit `add-member-iban-to-shares` ausgegeben.

Nicht Teil: Adressformatierung oder -prüfung (Ausgabe 1:1), weitere Felder (Telefon, Geburtsdatum), weitere Endpunkte.

## Capabilities

### New Capabilities

### Modified Capabilities
- `api-share-data`: `member` im Anteilschein enthält zusätzlich `addr_street`, `addr_zipcode`, `addr_location`.

## Impact

- Code: `gartenberg/api.py` (`MemberBankOut`), `gartenberg/tests/test_api.py`, README, `API-ANFORDERUNG-auszahlungsliste-adresse.md` (entfernen).
- API: rückwärtskompatibel (neue Felder); OpenAPI-Spezifikation wächst automatisch.
- Datenschutz: Die Adresse ist ein Personendatum, das mit der IBAN nun ebenfalls an Anteilscheinen ausgegeben wird; Zugang unverändert nur mit Token, `no-store`, Zugriffsprotokoll ohne Antwortinhalt.
- Keine neuen Abhängigkeiten, keine Migrationen, keine zusätzliche Abfrage (Mitglied per `select_related('member')` geladen).
