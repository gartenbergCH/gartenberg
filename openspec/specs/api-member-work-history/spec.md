# api-member-work-history Specification

## Purpose

Externe Systeme können die Abo-Historie eines Mitglieds und seine Arbeitseinsätze pro Jahr abrufen, um zu prüfen, ob die geforderten Einsätze geleistet wurden.

## Requirements

### Requirement: Abo-Historie eines Mitglieds
`GET /api/members/{id}/work-history` SHALL für ein existierendes Mitglied ein JSON-Objekt mit `member_id`, `subscriptions` und `assignment_years` liefern. `subscriptions` MUST alle Abos enthalten, in denen das Mitglied je Mitglied (Mitgliedschaft) oder Hauptbezüger war, auch beendete und deaktivierte, aufsteigend nach `start_date`, dann `id`.

#### Scenario: Mitglied mit zwei Abos
- **GIVEN** ein Mitglied mit einem beendeten und einem laufenden Abo
- **WHEN** seine Historie mit gültigem Token abgerufen wird
- **THEN** enthält `subscriptions` beide Abos, das ältere zuerst

#### Scenario: Mitglied als Hauptbezüger ohne Mitgliedschaftseintrag
- **GIVEN** ein Abo, dessen Hauptbezüger keinen Mitgliedschaftseintrag hat
- **WHEN** die Historie des Hauptbezügers abgerufen wird
- **THEN** enthält `subscriptions` das Abo

#### Scenario: Mitglied ohne Abo
- **GIVEN** ein Mitglied ohne Abo
- **WHEN** seine Historie abgerufen wird
- **THEN** sind `subscriptions` und `assignment_years` leere Listen

### Requirement: Felder eines Abos der Historie
Jedes Abo der Historie MUST `id`, `start_date`, `end_date`, `activation_date`, `cancellation_date`, `deactivation_date` (`YYYY-MM-DD` oder `null`), `primary_member`, `memberships` und `parts` enthalten.

#### Scenario: Laufendes Abo
- **GIVEN** ein aktiviertes Abo ohne Kündigung und Deaktivierung
- **WHEN** die Historie abgerufen wird
- **THEN** ist `activation_date` ein Datum im Format `YYYY-MM-DD`, `cancellation_date` und `deactivation_date` sind `null`

### Requirement: Zugriff auf die Abo-Historie
`GET /api/members/{id}/work-history` MUST ohne Token mit `401` und bei unbekanntem Mitglied mit `404` antworten.

#### Scenario: Unbekanntes Mitglied
- **WHEN** die Historie einer nicht existierenden Id abgerufen wird
- **THEN** antwortet die API mit `404`

#### Scenario: Ohne Token
- **WHEN** die Historie eines Mitglieds ohne Token abgerufen wird
- **THEN** antwortet die API mit `401`

### Requirement: Mitgliedschaften in der Historie
Jedes Abo der Historie SHALL `memberships` mit allen Mitgliedern des Abos (Haupt- und Mitbezüger) liefern, je `member` (`id`, `first_name`, `last_name`, ohne E-Mail und Adresse), `join_date` und `leave_date` (`null` = offen). `primary_member` MUST wie `member` nur `id`, `first_name`, `last_name` enthalten oder `null` sein.

#### Scenario: Mitbezüger mit Teilzeitfenster
- **GIVEN** ein Abo mit Hauptbezüger und einem Mitbezüger, der am 2022-01-01 beitrat und am 2023-03-31 austrat
- **WHEN** die Historie abgerufen wird
- **THEN** enthält `memberships` beide mit `join_date` und `leave_date` (beim Hauptbezüger `leave_date` `null`)

#### Scenario: Keine E-Mail der Mitbezüger
- **WHEN** die Historie abgerufen wird
- **THEN** enthalten `primary_member` und `memberships[].member` kein Feld `email`

### Requirement: Ergänzter Hauptbezüger in der Historie
Hat der Hauptbezüger keinen Mitgliedschaftseintrag, MUST ihn die API in `memberships` ergänzen: `join_date` aus Aktivierungsdatum, sonst `start_date`; `leave_date` aus Deaktivierungsdatum, sonst `end_date`.

#### Scenario: Hauptbezüger ohne Eintrag
- **GIVEN** ein aktiviertes und deaktiviertes Abo, dessen Hauptbezüger keinen Mitgliedschaftseintrag hat
- **WHEN** die Historie abgerufen wird
- **THEN** enthält `memberships` den Hauptbezüger mit dem Aktivierungsdatum als `join_date` und dem Deaktivierungsdatum als `leave_date`

### Requirement: Bestandteile in der Historie
`parts` MUST in der Historie alle Bestandteile des Abos mit `type` (`id`, `name`, `category`, `required_assignments`, `trial_days`) und ihren drei Daten enthalten, wie bei `GET /api/subscriptions/{id}`.

#### Scenario: Bestandteil mit Soll
- **GIVEN** ein Abo mit Bestandteil des Typs «Ganz» (Kategorie «Gemüse», 8 Einsätze, keine Probetage)
- **WHEN** die Historie abgerufen wird
- **THEN** enthält `parts` den Typ mit `name`, `category`, `required_assignments: 8.0`, `trial_days: 0` und die drei Daten

### Requirement: Einsätze pro Kalenderjahr
`assignment_years` SHALL eine Zeile je Geschäftsjahr (aktuell gleich Kalenderjahr) vom Jahr des frühesten Abos (frühestes `start_date` oder `join_date`) bis zum aktuellen Jahr (bei späteren Einsätzen bis zu deren Jahr) enthalten, aufsteigend, auch Jahre ohne Einsatz mit `count: 0` und `amount: "0.00"`.

#### Scenario: Jahr ohne Einsätze
- **GIVEN** ein Abo seit 2021 mit Einsätzen nur 2022
- **WHEN** die Historie abgerufen wird
- **THEN** enthält `assignment_years` jedes Jahr von 2021 bis heute; 2021 hat `count: 0`, `amount: "0.00"` und leere `subscriptions`

### Requirement: Felder einer Jahreszeile
Eine Zeile von `assignment_years` MUST `year`, `count` (Anzahl Einsätze), `amount` (Summe der Einsatzeinheiten als String mit zwei Nachkommastellen) und `subscriptions` (je Abo `subscription_id`, `count`, `amount`, nur Abos mit mindestens einem Einsatz im Jahr) enthalten.

#### Scenario: Summe der Einsätze
- **GIVEN** 2022 neun Einsätze mit zusammen 9.5 Einheiten
- **WHEN** die Historie abgerufen wird
- **THEN** hat die Zeile 2022 `count: 9`, `amount: "9.50"` und ein Abo mit denselben Werten

### Requirement: Zählregel für Einsätze
Ein Einsatz SHALL für ein Abo zählen, wenn er einem Mitglied des Abos gehört und das Datum des Job-Zeitpunkts (in der Zeitzone der Installation) im Fenster dieses Mitglieds auf diesem Abo liegt: `join_date` bis `leave_date`, Grenzen inklusive, leeres `leave_date` unbegrenzt. Ein Mitglied ohne `join_date` MUST nicht zählen. Das Jahr ist das Jahr dieses Datums. Absenzen und Zuschläge MUST unberücksichtigt bleiben.

#### Scenario: Einsatz am Grenztag
- **GIVEN** ein Mitglied mit `join_date` 2022-01-01 und `leave_date` 2023-03-31; Einsätze am 2021-12-31, 2022-01-01, 2023-03-31 und 2023-04-01
- **WHEN** die Historie abgerufen wird
- **THEN** zählen nur die Einsätze vom 2022-01-01 und 2023-03-31

#### Scenario: Einsatz eines Mitbezügers
- **GIVEN** ein Mitbezüger mit Einsatz im Fenster seiner Mitgliedschaft
- **WHEN** die Historie des Hauptbezügers abgerufen wird
- **THEN** zählt dieser Einsatz im Abo und im Jahr

#### Scenario: Spätabend-Einsatz
- **GIVEN** ein Einsatz am letzten Tag des Fensters um 23:30 Ortszeit
- **WHEN** die Historie abgerufen wird
- **THEN** zählt er (Datum in Ortszeit, nicht UTC)

### Requirement: Einmalige Zählung in der Jahressumme
Die Jahressumme (`count`, `amount`) MUST jeden Einsatz genau einmal zählen, auch wenn er wegen überlappender Mitgliedschaften zu mehreren Abos passt; die Summe von `subscriptions[]` darf dann grösser sein.

#### Scenario: Überlappende Mitgliedschaften
- **GIVEN** ein Mitglied in zwei Abos, deren Fenster sich überlappen, mit einem Einsatz im Überlappungstag
- **WHEN** die Historie abgerufen wird
- **THEN** zählt die Jahreszeile den Einsatz einmal, beide Abos weisen ihn aus

### Requirement: Antwortzeit und Abfragen
Die Historie SHALL mit einer festen Zahl von Datenbankabfragen unabhängig von der Zahl der Abos und Einsätze berechnet werden und innerhalb von 10 Sekunden antworten.

#### Scenario: Abfragen wachsen nicht mit den Einsätzen
- **GIVEN** zwei Mitglieder-Szenarien mit 2 bzw. 20 Einsätzen
- **WHEN** die Historie abgerufen wird
- **THEN** ist die Zahl der Abfragen gleich

### Requirement: Selbsterklärende OpenAPI-Beschreibung
Die OpenAPI-Spezifikation (`/api/openapi.json`) SHALL den Endpunkt `GET /api/members/{id}/work-history` und seine Schemas so beschreiben, dass ein Konsument ohne weitere Unterlagen versteht, was geliefert und wie gezählt wird. Jedes Feld der Antwort MUST eine deutsche Beschreibung haben, `404`/`401` MUST dokumentiert sein, und die Antwort MUST ein Beispiel enthalten.

#### Scenario: Alle Felder beschrieben
- **WHEN** die Schemas des Endpunkts in der Spezifikation geprüft werden
- **THEN** hat jedes Feld (z.B. `assignment_years[].count`, `amount`, `subscriptions[].subscription_id`, `memberships[].leave_date`, `parts[].type.required_assignments`, `trial_days`) eine nicht leere Beschreibung

#### Scenario: Fehler und Beispiel dokumentiert
- **WHEN** der Endpunkt in der OpenAPI-Spezifikation geprüft wird
- **THEN** sind die Antworten `401` und `404` beschrieben, und die Antwort `200` enthält ein Beispiel

### Requirement: Zählregel in der OpenAPI-Beschreibung
Der Endpunkt `GET /api/members/{id}/work-history` MUST in seiner OpenAPI-Beschreibung die Zählregel nennen (Mitglied des Abos, Fenster `join_date` bis `leave_date` inklusive, Datum in Ortszeit, Einsätze von Mitbezügern, einmalige Zählung in der Jahressumme, Absenzen und Zuschläge nicht berücksichtigt, Jahr gleich Geschäftsjahr).

#### Scenario: Zählregel in der Spezifikation
- **WHEN** die OpenAPI-Spezifikation abgerufen wird
- **THEN** enthält die Beschreibung des Pfads `/api/members/{id}/work-history` die Zählregel und die Hinweise zu Mitbezügern, Dedup, Absenzen/Zuschlägen

### Requirement: Beschriebene Zusatzfelder
In der OpenAPI-Spezifikation SHALL `ShareOut.value` mit Einheit (CHF) und Format (String, zwei Nachkommastellen) sowie `PartTypeOut.required_assignments` («Soll-Einsätze pro Jahr, nicht anteilig; ohne Zuschläge und Absenzen») und `trial_days` («0 = kein Probe-Typ; Soll bezieht sich dann auf die Probedauer») beschrieben sein. Die Gesamtbeschreibung der API MUST das Zahlenformat nennen: Beträge der Rechnungen als Gleitkommazahl, `value` und `amount` der Arbeitseinsätze als String.

#### Scenario: Beschreibung der Zusatzfelder
- **WHEN** die OpenAPI-Spezifikation abgerufen wird
- **THEN** tragen `value`, `required_assignments` und `trial_days` Beschreibungen mit den genannten Angaben und die API-Beschreibung nennt beide Zahlenformate

### Requirement: Künftige und nicht aktivierte Abos und Bestandteile
`GET /api/members/{id}/work-history` SHALL Abos und Bestandteile unabhängig von ihren Daten liefern, auch solche, die erst in der Zukunft beginnen oder noch nicht aktiviert sind (`activation_date` `null`). Eine Datumsfilterung MUST NOT stattfinden. Die Bestandteile eines Abos MUST nach `activation_date` aufsteigend sortiert sein, nicht aktivierte zuletzt, dann nach Id.

#### Scenario: Abo für das Folgejahr ohne Aktivierung
- **GIVEN** ein Abo des Mitglieds mit `start_date` am 1.1. des Folgejahrs, ohne Aktivierungsdatum, mit einem Bestandteil «Einsatz nachholen» ohne Daten
- **WHEN** die Historie des Mitglieds abgerufen wird
- **THEN** enthält `subscriptions` das Abo und `parts` den Bestandteil mit `activation_date: null` und `deactivation_date: null`

#### Scenario: Zukünftiger Bestandteil in laufendem Abo
- **GIVEN** ein aktives Abo mit einem Bestandteil «Einsatz nachholen», `activation_date` 1.1. und `deactivation_date` 31.12. des Folgejahrs
- **WHEN** die Historie abgerufen wird
- **THEN** enthält `parts` den Bestandteil mit beiden Daten, hinter den bereits aktivierten Bestandteilen

### Requirement: Zeitraum eines Bestandteils in der OpenAPI-Beschreibung
Die OpenAPI-Spezifikation SHALL beschreiben, dass ein Bestandteil nur `activation_date` und `deactivation_date` als eigene Zeitraumdaten hat. Beginn MUST als `parts[].activation_date`, sonst `start_date` des Abos beschrieben sein; Ende als `parts[].deactivation_date`, sonst `deactivation_date` des Abos, sonst `end_date` des Abos, sonst offen.

#### Scenario: Ableitung beschrieben
- **WHEN** die OpenAPI-Spezifikation abgerufen wird
- **THEN** nennen die Beschreibungen von `parts` und der Abo-Daten die Ableitungsregel und dass ein fehlendes Ende «offen» heisst

### Requirement: Abo-Wunschdaten und keine Bestandteil-Zeitraumfelder
`start_date` und `end_date` des Abos MUST in der OpenAPI-Spezifikation als Wunschdaten beschrieben sein, `end_date` als nur bei Kündigung gesetzt. Die API MUST am Bestandteil keine Felder `start_date`/`end_date` liefern.

#### Scenario: Keine erfundenen Felder
- **WHEN** ein Bestandteil abgerufen wird
- **THEN** enthält er nur `type`, `activation_date`, `cancellation_date` und `deactivation_date`

### Requirement: Paketname der Bestandteile in der Historie
`parts[].type` jedes Abos der Historie SHALL wie bei `GET /api/subscriptions/{id}` das Feld `bundle_name` (Name des Abo-Pakets, `""` ohne Paketname) enthalten.

#### Scenario: Bestandteil mit Paketname
- **GIVEN** ein Abo mit Bestandteil des Typs «Ganz» im Paket «Gemüse Ganz»
- **WHEN** die Historie abgerufen wird
- **THEN** enthält `parts[].type` `bundle_name: "Gemüse Ganz"`

### Requirement: Id der Bestandteile in der Historie
`parts[]` jedes Abos der Historie SHALL wie bei `GET /api/subscriptions/{id}` das Feld `id` (Id des Bestandteils) enthalten.

#### Scenario: Bestandteil mit Id
- **GIVEN** ein Abo mit einem Bestandteil
- **WHEN** die Historie abgerufen wird
- **THEN** enthält `parts[]` dieselbe `id` wie `GET /api/subscriptions/{id}`
