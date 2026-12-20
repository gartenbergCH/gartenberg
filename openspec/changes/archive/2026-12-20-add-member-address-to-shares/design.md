# Design

## Context

`ShareOut.member` nutzt `MemberBankOut(MemberOut)` mit `iban`. `MemberDetailOut(MemberOut)` (Hauptbezüger der Abos) hat `addr_street`, `addr_zipcode`, `addr_location` und `notes`. Die Shares-Abfrage lädt das Mitglied schon per `select_related('member')`; die Adresse liegt in derselben Tabelle. Siehe proposal.md zum Umfang.

## Goals / Non-Goals

**Goals:** `member.addr_street/addr_zipcode/addr_location` an Anteilscheinen (Einzel und Liste), 1:1 aus juntagrico, ohne weitere Abfragen.

**Non-Goals:** Adresse an Rechnungen, `notes` an Anteilscheinen, Formatierung oder Prüfung.

## Decisions

- **`MemberBankOut` um drei Felder erweitern** (gleiche Namen und Typen wie in `MemberDetailOut`), statt `MemberDetailOut` plus `iban` zu verwenden: vermeidet, dass `notes` (interne Bemerkungen) an Anteilscheinen erscheinen. Alternative: Mehrfachvererbung/neues Schema `MemberDetailBankOut`; verworfen, da `notes` mitkäme oder doppelte Felddefinitionen entstünden. Der Schemaname bleibt (Umbenennen wäre eine unnötige Vertragsänderung der OpenAPI-Komponente); die Beschreibung des Schemas/der Felder nennt die Adresse.
- **Werte unverändert:** Die Felder sind in juntagrico Strings (Standard `""`); keine Umwandlung.
- **OpenAPI als Vertrag:** `Field(description=…)` an den neuen Feldern, geprüft über den bestehenden OpenAPI-Beschreibungstest.

## Risks / Trade-offs

- [Mehr Personendaten an Shares] → gleicher Zugang (Token, `no-store`, kein Inhalt im Protokoll); nur Felder, die der Abnehmer für die Auszahlungsliste braucht.
- [Abnehmer erwartet `notes` oder weitere Felder] → laut Anforderung nicht verlangt; additiv nachrüstbar.
