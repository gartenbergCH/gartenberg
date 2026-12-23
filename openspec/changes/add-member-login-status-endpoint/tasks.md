# Tasks

## 1. API

- [x] 1.1 Tests in `gartenberg/tests/test_api.py` für `GET /api/members/{id}`: genau die fünf Felder bei einem Mitglied mit Adresse, IBAN und Bemerkungen, ohne Anteilschein und Abo; `login_active` für aktives Login, `user.is_active = False`, Deaktivierungsdatum gestern, heute und morgen; Anteilschein von A auf B umgehängt; `404` mit `detail`; `401` ohne Angaben zum Mitglied. Prüfung: neue Tests schlagen vor 1.2 fehl
- [x] 1.2 In `gartenberg/api.py` `MemberLoginOut(MemberOut)` mit `login_active` und Resolver einführen, `MemberBankOut` davon ableiten, «Nur an Anteilscheinen.» bei `login_active` entfernen und den Endpunkt mit deutscher Zusammenfassung und Beschreibung ergänzen. Prüfung: Tests aus 1.1 und die bestehenden Tests zu Anteilscheinen und Abfragezahl grün
- [x] 1.3 OpenAPI-Tests erweitern: Pfad `/api/members/{id}` mit `200`, `401`, `404`; `login_active` in `MemberLoginOut` als nicht nullbares Pflichtfeld mit Beschreibung. `test_login_active_only_on_shares` passend zur geänderten Anforderung umbenennen. Prüfung: Tests grün, `MemberOut` und `MemberDetailOut` weiterhin ohne `login_active`
- [x] 1.4 README, Abschnitt «Schreibgeschützte API»: Endpunkt mit Feldern und Bedeutung von `404` aufführen, bei `GET /api/shares/{id}` «ebenfalls nur an Anteilscheinen» korrigieren und unter «Personenbezogene Daten» erwähnen, dass Name und E-Mail jedes Mitglieds abrufbar sind. Prüfung: Abschnitt widerspricht der Spezifikation nirgends

## 2. Gesamtprüfung

- [x] 2.1 `tooling/docker.sh test` und `tooling/docker.sh lint` ausführen. Prüfung: beide grün (E2E nicht nötig, keine Oberfläche betroffen)

## Workflow follow-up

- Dem Abnehmer mitteilen: Id des bisherigen Mitglieds vor dem Umhängen speichern; `404` mit JSON-Antwort als «Mitglied gelöscht» werten.
