# Proposal

## Why

Das Dashboard bearbeitet Anteilschein-Kündigungen (UC-017). In den Schritten «Arbeitseinsätze prüfen» und «Auszahlung klären» braucht es den Wert des Anteilscheins und die Arbeitseinsätze des Mitglieds über alle Abo-Laufzeiten, inklusive Jahre ohne Einsatz. Beides ist über die API heute nicht abrufbar. Die Wunschliste `API-ERWEITERUNG-ANTEILSCHEIN-KUENDIGUNG.md` beschreibt die Daten; sie war für eine Direkt-SQL-Implementierung formuliert. Die API lebt aber in diesem Repo (django-ninja, `gartenberg/api.py`). Diese Change setzt die Wünsche dort mit den vorhandenen Konventionen um.

## What Changes

Alles bleibt schreibgeschützt und rückwärtskompatibel (nur neue Felder und ein neuer Endpunkt).

- **Anteilschein** (`ShareOut`, also `GET /api/shares/{id}` und `GET /api/shares`): neues Feld `value` (Wert in CHF, Dezimalzahl als String mit zwei Nachkommastellen, z.B. `"250.00"`).
- **Neuer Endpunkt** `GET /api/members/{id}/work-history`: alle Abos des Mitglieds (auch beendete) mit Mitgliedschaften und Bestandteilen sowie die Arbeitseinsätze pro Kalenderjahr (gesamt und pro Abo), auch Jahre mit 0 Einsätzen. `404` bei unbekanntem Mitglied.
- **Bestandteil-Typ** (`PartTypeOut`, wiederverwendet): neue Felder `required_assignments` (Soll-Einsätze pro Jahr) und `trial_days` (Probetage, 0 = kein Probe-Typ), damit der neue Endpunkt dieselben Schemas nutzt wie `GET /api/subscriptions/{id}`. `trial_days` ist nötig, weil juntagrico das Soll von Probe-Bestandteilen auf die Probedauer bezieht, nicht auf das Jahr.

### Abgleich mit juntagrico (2.1.3)

- **Zählregel stimmt:** `assignments_in_subscription_membership` zählt Einsätze der Abo-Mitglieder mit `join_date <= Job-Datum` und `leave_date` leer oder `>=` Job-Datum (inklusive Grenzen), Summe von `Assignment.amount`; das Job-Datum ist `job.time` als Datum in der aktuellen Zeitzone. Ein Mitglied ohne `join_date` ist noch nicht beigetreten und zählt nicht.
- **Geschäftsjahr:** juntagrico rechnet mit dem Geschäftsjahr (`BUSINESS_YEAR_START`). Hier ist es 1.1., also gleich dem Kalenderjahr; `year` ist das Geschäftsjahr und wird per Test an diese Einstellung gebunden.
- **Soll ist nicht `required_assignments`:** juntagrico berechnet das Soll anteilig nach Dauer des Bestandteils (Probe-Typen nach Probedauer) plus Zuschläge. Die Wunschliste lässt Zuschläge und Absenzen bewusst weg; das Dashboard darf `required_assignments` nur als Hinweis zeigen, nicht als berechnetes Soll.

### Abweichungen von der Wunschliste

- **ORM statt SQL:** Umsetzung mit dem Django-ORM und festen Abfragen; die Tabellennamen und das nicht vorhandene `docs/postgresql-database-schema.md` der Wunschliste sind nicht massgebend. Die Zählregel gilt unverändert.
- **Datenschutz:** In `work-history` erscheinen Mitglieder nur mit `id`, `first_name`, `last_name` (wie in der Wunschliste), nicht mit E-Mail oder Adresse.
- **Zeitzone:** Für Zeitfenster und Kalenderjahr zählt das Datum des Job-Zeitpunkts in der Zeitzone der Installation (Europe/Zurich), nicht UTC.
- **Zahlenformat:** `value` und `amount` als String (wie gewünscht), obwohl bestehende Beträge (`BillOut.amount`) Gleitkommazahlen sind. Die Dashboard-Seite soll Geld exakt halten; die Abweichung wird in der OpenAPI-Beschreibung benannt.

Nicht Teil: Absenzen und Zuschläge (juntagrico 2.1), schreibende Endpunkte, Prüfung gegen das Soll (macht der Koordinator), Filter oder Paginierung auf `work-history`.

## Capabilities

### New Capabilities
- `api-member-work-history`: Abo-Historie und Arbeitseinsätze pro Jahr eines Mitglieds.

### Modified Capabilities
- `api-share-data`: neues Feld `value`.

## Impact

- Code: `gartenberg/api.py` (Schemas, Endpunkt, Aggregation), `gartenberg/tests/test_api.py`, README (Feld, Endpunkt, Datenschutzhinweis). Die Wunschliste `API-ERWEITERUNG-ANTEILSCHEIN-KUENDIGUNG.md` wird nach der Umsetzung entfernt.
- API: rückwärtskompatibel; die OpenAPI-Spezifikation wächst automatisch. `required_assignments` erscheint zusätzlich im bestehenden `GET /api/subscriptions/{id}`.
- Datenschutz: Namen von Mitbezügern erscheinen im neuen Endpunkt; Zugang nur mit Bearer-Token, Protokoll und `no-store` bestehen.
- Keine neuen Abhängigkeiten, keine Migrationen.
