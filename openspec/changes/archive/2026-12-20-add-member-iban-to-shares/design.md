# Design

## Context

`ShareOut.member` nutzt `MemberOut` (`id`, `first_name`, `last_name`, `email`). Dasselbe Schema bettet `BillOut` ein, und `MemberDetailOut` (Hauptbezüger der Abos) erbt davon. Ein Feld an `MemberOut` würde die IBAN daher auch in Rechnungen und Abos ausgeben. Die Abfrage der Anteilscheine lädt das Mitglied bereits per `select_related('member')`; `Member.iban` ist eine Spalte dieser Tabelle, es entsteht keine zusätzliche Abfrage. Siehe proposal.md zum Umfang.

## Goals / Non-Goals

**Goals:** `member.iban` an Anteilscheinen (Einzel und Liste), 1:1 aus juntagrico, ohne weitere Abfragen.

**Non-Goals:** IBAN in anderen Endpunkten, Normalisierung/Validierung, Scope-Modell, zweites Token.

## Decisions

- **Eigenes Schema statt `MemberOut` zu erweitern:** `MemberBankOut(MemberOut)` mit `iban: str`, nur an `ShareOut.member`. Alternative: `iban` an `MemberOut` (Anforderung «sollte»). Verworfen: Gibt die IBAN in Rechnungen und Abos frei, die sie nicht brauchen; das Feld lässt sich später bei Bedarf additiv nachziehen, das Zurücknehmen wäre ein Breaking Change. `MemberDetailOut` bleibt von `MemberOut` abgeleitet und damit ohne IBAN.
- **Wert unverändert:** Kein `strip`, keine Leerzeichenregel, keine Prüfung; `Member.iban` ist ein `CharField(blank=True, default='')`, also nie `null`. Die API liefert `""` für «keine». Eine Umwandlung in `null` wäre eine zusätzliche Regel ohne Nutzen, da der Abnehmer beides als leer behandelt.
- **Keine neue Berechtigungsstufe:** Es existiert ein einziges Token (`ApiToken`); alle Endpunkte teilen es. Ein Scope bräuchte Modell, Migration, Admin und Auswahl pro Aufruf. Der Zugang bleibt Token + `no-store` + Zugriffsprotokoll (ohne Antwortinhalt, das Protokoll enthält nur Methode, Pfad, Status, IP, Dauer). Das README erhält einen Hinweis, dass Shares-Antworten die IBAN enthalten.
- **OpenAPI als Vertrag:** `Field(description=…)` am neuen Feld («IBAN wie in juntagrico erfasst, unverändert; `""`, wenn keine erfasst ist; nur an Anteilscheinen»). Die Kontrolle erfolgt über den bestehenden OpenAPI-Beschreibungstest.

## Risks / Trade-offs

- [Personendatum in der API] → nur mit Token, `no-store`, im Zugriffsprotokoll keine Inhalte; nur an Shares, keine Streuung auf weitere Endpunkte.
- [Abnehmer erwartet `iban` auch an Rechnungen/Abos] → laut Anforderung nicht zwingend; später additiv nachrüstbar.
- [Unterschiedliche Mitglieds-Schemas in einer API] → in der OpenAPI-Spezifikation sichtbar als eigenes Schema; Konsumenten lesen den Schlüssel am konkreten Endpunkt.
- [Ungültige IBAN-Texte in der Datenbank] → werden unverändert ausgegeben (wie gefordert); die Prüfung liegt bei der Erfassung in juntagrico (`validate_iban`).
