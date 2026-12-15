# Tasks

## 1. Rechnungen

- [x] 1.1 `BillOut` um `published`, `open_amount` (Betrag minus Zahlungen, auf 2 Stellen gerundet) und `member` (`MemberOut`) erweitern; Prefetch von `payments` und `select_related('member')` für Einzel-, Listen- und Abo-Rechnungen. Test: Rechnung ohne Zahlung, mit Teilzahlungen (`open_amount` 50.25 bei 120.50 − 50.00 − 20.25), nicht zugestellt, Person
- [x] 1.2 Filter `published` und `until` für `GET /api/bills`. Tests: `published=true`, `until` inklusive Stichtag, Kombination `paid=false&published=true&until=…` (Mahnkandidaten), `since`+`until`

## 2. Abos

- [x] 2.1 `SubscriptionOut` um `creation_date`, `start_date`, `depot` (`{id, name}`) erweitern; `select_related('depot')`. Test: Felder vorhanden, Erfassungsdatum `null` möglich
- [x] 2.2 `MemberDetailOut` (`addr_street`, `addr_zipcode`, `addr_location`, `notes`) für `SubscriptionOut.primary_member`; `ShareOut.member` bleibt `MemberOut`. Tests: Adressfelder beim Abo, `null` ohne Hauptbezüger, keine Adresse bei Anteilschein und Rechnung
- [x] 2.3 `PartTypeOut.category` (Kategoriename, `""` ohne Kategorie); Prefetch `parts__type__bundle__category`. Tests: Typ mit und ohne Kategorie
- [x] 2.4 Filter `not_deactivated_before` und `part_type_name_contains` (`min_length=1`, ohne Gross-/Kleinschreibung, per Unterabfrage) für `GET /api/subscriptions`; `_filtered()` um `Q`-Filter erweitern. Tests: Deaktivierung leer/später/früher, Probeabo-Treffer, zwei passende Bestandteile ergeben ein Abo und `count` 1, leerer Wert ergibt `422`, Filter allein genügt für die Filterpflicht

## 3. Anteilscheine

- [x] 3.1 Filter `not_paid_back_before` für `GET /api/shares`. Tests: Rückzahlung leer/später/früher, Filter allein genügt für die Filterpflicht

## 4. Abfragen, OpenAPI, Dokumentation

- [x] 4.1 `assertNumQueries`-Tests für Abo- und Rechnungslisten auf die neuen Prefetches anpassen; Nachweis: Zahl der Abfragen wächst nicht mit der Listenlänge
- [x] 4.2 OpenAPI-Test: neue Felder und Parameter erscheinen im Dokument; Parameter und Felder auf Deutsch beschreiben
- [x] 4.3 README: neue Felder, Filter und Mahn-Beispiel (`/api/bills?paid=false&published=true&until=…`); Datenschutzhinweis um Adresse/Bemerkungen ergänzen
- [x] 4.4 `tooling/docker.sh test` und `tooling/docker.sh lint` grün; E2E-Laufzeit unverändert (Baseline ≤ 4 Minuten)
