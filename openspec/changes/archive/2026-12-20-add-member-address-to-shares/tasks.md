# Tasks

## 1. API

- [x] 1.1 `MemberBankOut` in `gartenberg/api.py` um `addr_street`, `addr_zipcode`, `addr_location` (`str`, mit deutscher `Field(description=…)`) erweitern; Schema-Beschreibung/Kommentar anpassen. `MemberOut`, `MemberDetailOut` und `MemberRefOut` bleiben unverändert, kein `notes`. Prüfung: Share-Tests grün
- [x] 1.2 Tests in `gartenberg/tests/test_api.py` (`member_bank_json` um die Adressfelder ergänzen, `member_json` für Rechnungen unverändert): Einzelabruf mit Adresse, leerer Adresswert als `""`, Liste `GET /api/shares?ids=…` mit zwei Adressen, `401` ohne Token ohne Adresse im Body, kein `notes` in `member` des Anteilscheins, keine Adressfelder in Rechnung und `work-history`. Bestehende Share-Tests anpassen
- [x] 1.3 Abfragezahl: bestehenden `assertNumQueries`-Test für die Shares-Liste prüfen bzw. ergänzen (keine zusätzliche Abfrage)
- [x] 1.4 OpenAPI-Test: die drei Felder im Schema `MemberBankOut` mit nicht leerer Beschreibung; in `MemberOut` nicht vorhanden; `notes` nicht in `MemberBankOut`

## 2. Dokumentation und Abschluss

- [x] 2.1 README (Abschnitt «Schreibgeschützte API», `GET /api/shares/{id}`, Zeile zu `member`): die drei Adressfelder aufführen, Datenschutzhinweis anpassen. Prüfung: Abschnitt nennt die Felder
- [x] 2.2 `API-ANFORDERUNG-auszahlungsliste-adresse.md` entfernen (Inhalt ist in den Specs)
- [x] 2.3 `tooling/docker.sh test` und `tooling/docker.sh lint` grün; E2E nur falls Share-Anzeige betroffen (nicht erwartet; Baseline ≈ 2:27)
- [x] 2.4 Dem Abnehmer mitteilen: `addr_street`, `addr_zipcode`, `addr_location` an `shares[*].member`, `""` wenn nicht erfasst, kein `notes`
