# Tasks

## 1. API

- [x] 1.1 Schema `MemberBankOut(MemberOut)` mit `iban: str` und deutscher Feldbeschreibung in `gartenberg/api.py`; `ShareOut.member` darauf umstellen. `MemberOut`, `MemberDetailOut` und `MemberRefOut` bleiben unverändert. Prüfung: `tooling/docker.sh test` für die Share-Tests grün
- [x] 1.2 Tests in `gartenberg/tests/test_api.py` (Hilfsfunktion `member_json` für Rechnungen/Abos unverändert lassen, für Shares um `iban` ergänzen): Mitglied mit IBAN inkl. Leerzeichen unverändert (Einzelabruf), Mitglied ohne IBAN `""`, Liste `GET /api/shares?ids=…` mit zwei verschiedenen IBANs, `401` ohne Token ohne IBAN im Body, kein `iban` in Rechnung, Abo (Hauptbezüger) und `work-history`. Bestehende Share-Tests an die neue Antwort anpassen
- [x] 1.3 Abfragezahl: Test (oder bestehender `assertNumQueries`-Test), dass die Shares-Liste durch `iban` keine zusätzliche Abfrage auslöst
- [x] 1.4 OpenAPI-Test: `iban` im Schema des Share-Mitglieds mit nicht leerer Beschreibung vorhanden, in `MemberOut`/`MemberDetailOut` nicht vorhanden

## 2. Dokumentation und Abschluss

- [x] 2.1 README (Abschnitt «Schreibgeschützte API», `GET /api/shares/{id}`): `member.iban` aufführen und Datenschutzhinweis ergänzen (IBAN nur an Anteilscheinen, `""` wenn nicht erfasst, Zugang nur mit Token). Prüfung: Abschnitt nennt das Feld
- [x] 2.2 `API-ANFORDERUNG-IBAN.md` entfernen (Inhalt ist in den Specs). Prüfung: Datei nicht mehr vorhanden, `git status` zeigt nur die Löschung und die Änderungen dieser Change
- [x] 2.3 `tooling/docker.sh test` und `tooling/docker.sh lint` grün; E2E nur falls Share-Anzeige betroffen (nicht erwartet; Baseline ≈ 2:27, Abbruch deutlich darüber)
- [x] 2.4 Dem Abnehmer mitteilen: Schlüssel `iban` an `shares[*].member`, `""` statt `null`, nur an Anteilscheinen
