# Tasks

## 1. Filter `member_id` für Anteilscheine

- [x] 1.1 In `list_shares` (`gartenberg/api.py`) den Parameter `member_id` (Integer, deutsche Beschreibung) ergänzen und als `member_id=member_id` an `_filtered` übergeben; Tests in `gartenberg/tests/test_api.py` für alle Szenarien der Spec («Anteilscheine eines Mitglieds» inkl. zurückbezahltem Anteilschein, «Mitglied ohne Anteilscheine» mit unbekannter Id, «Kombination mit anderen Filtern», «Ungültige Mitglieds-Id»); `/api/openapi.json` beschreibt den Parameter (bestehende Parameterliste im Test ergänzen); `tooling/docker.sh test` ist grün

## 2. Dokumentation und Abschluss

- [x] 2.1 README: `?member_id=…` bei `/api/shares` ergänzen
- [x] 2.2 `tooling/docker.sh lint` und `tooling/docker.sh test` laufen fehlerfrei; `openspec validate add-shares-member-filter --strict` ist grün
- [x] 2.3 Dem Dashboard die Fertigstellung mitteilen
