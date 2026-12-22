# Tasks

## 1. API

- [x] 1.1 Tests in `gartenberg/tests/test_api.py` ergänzen: `login_active` je einzeln und in der Liste für aktives Login, `user.is_active = False` und Deaktivierungsdatum heute (`is_active` bleibt `true`), dazu Deaktivierungsdatum morgen → `true`. `member_bank_json` um das Feld erweitern. Prüfung: neue Tests schlagen vor 1.2 fehl
- [x] 1.2 In `gartenberg/api.py` `login_active: bool` mit deutscher Beschreibung (beide Sperren, nie `null`, nur an Anteilscheinen) und Resolver an `MemberBankOut`; `_shares()` auf `select_related('member__user')` umstellen. Prüfung: Tests aus 1.1 und `test_query_count_independent_of_list_length` grün; letzterer schlägt mit `select_related('member')` fehl
- [x] 1.3 Tests zur Abgrenzung: `login_active` fehlt in Rechnung, Abo und `work-history`; im OpenAPI-Schema `MemberBankOut` ist es Pflichtfeld mit `type: boolean`, ohne `anyOf`/`nullable` und mit Beschreibung, in `MemberOut` und `MemberDetailOut` fehlt es. Prüfung: Tests grün
- [x] 1.4 README, Abschnitt «Schreibgeschützte API», `GET /api/shares/{id}`: `login_active` mit Bedeutung aufführen. Prüfung: Abschnitt nennt das Feld und beide Sperren

## 2. Gesamtprüfung

- [x] 2.1 `tooling/docker.sh test` und `tooling/docker.sh lint` ausführen. Prüfung: beide grün (E2E nicht nötig, keine Oberfläche betroffen)

## Workflow follow-up

- Dem Abnehmer mitteilen: `false` gilt auch bei deaktiviertem Mitglied; Akzeptanzkriterium 3 entfällt; das Feld gibt es nur an Anteilscheinen.
