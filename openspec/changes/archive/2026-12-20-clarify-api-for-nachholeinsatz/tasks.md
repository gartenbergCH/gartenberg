# Tasks

## 1. Filter `member_id` auf der Abo-Liste

- [x] 1.1 In `gartenberg/api.py` den Filter `member_id` zu `list_subscriptions` hinzufügen (Hauptbezüger oder Mitgliedschaft, `distinct`) mit deutscher Parameterbeschreibung; Tests in `gartenberg/tests/test_api.py` für die Szenarien «Abos eines Mitglieds», «Einsatz nachholen eines Mitglieds» (kombiniert mit `part_type_name_contains`) und «Ungültige Mitglieds-Id»; prüfen mit `tooling/docker.sh test`
- [x] 1.2 README: Filter `member_id` bei `/api/subscriptions` ergänzen; prüfen, dass der Eintrag zur Liste der übrigen Filter passt

## 2. Künftige Bestandteile und Zeitraum-Beschreibung

- [x] 2.1 Tests in `gartenberg/tests/test_api_work_history.py`: Abo mit `start_date` im Folgejahr ohne Aktivierung und Bestandteil ohne Daten; aktives Abo mit Bestandteil `activation_date` 1.1./`deactivation_date` 31.12. des Folgejahrs, sortiert hinter den aktivierten; Bestandteil enthält nur die vier Felder (`tooling/docker.sh test`; Testdaten gemäss `gartenberg/tests/test_email_category.py`, juntagrico validiert Daten streng)
- [x] 2.2 In `gartenberg/api.py` die Feldbeschreibungen von `PartOut` (`parts`, `activation_date`, `deactivation_date`) und der Abo-Felder `start_date`/`end_date` um die Ableitungsregel ergänzen (Wunschdaten, `end_date` nur bei Kündigung, `null` am Ende = offen); Test, der die Beschreibungen in `/api/openapi.json` prüft (analog `test_every_field_is_described`)
- [x] 2.3 README: Abschnitt zum Zeitraum eines Bestandteils (Regel aus dem Proposal) und Hinweis auf `type.id` als stabilen Schlüssel

## 3. Abschluss

- [x] 3.1 `tooling/docker.sh lint` und `tooling/docker.sh test` laufen fehlerfrei
- [x] 3.2 `API-ANFORDERUNG-einsatz-nachholen.md` entfernen und dem Dashboard die Klarstellung (kein Bestandteil-`start_date`/`end_date`, Ableitungsregel, `member_id`-Filter) mitteilen; Delta-Specs mit `openspec validate clarify-api-for-nachholeinsatz --strict` prüfen
