# subscription-consistency-report Specification

## Purpose

Widersprüchliche Abodaten, die sich in der Datenverwaltung trotz Prüfung noch erfassen lassen, fallen auf, bevor sie Rechnungen, Einsatzzählung oder Auswertungen verfälschen.

## Requirements

### Requirement: Inkonsistentes Abo
Als inkonsistent SHALL ein Abo gelten, wenn ein Bestandteil heute oder früher aktiviert wurde und bis zu diesem Aktivierungsdatum niemand dem Abo beigetreten ist. Das MUST für alle Bestandteile und auch für beendete Abos gelten; Austrittsdaten sind unerheblich.

#### Scenario: Beitritt nachträglich verschoben
- **GIVEN** ein Abo mit Bestandteil ab 1.1. und Beitritt am 1.1.
- **WHEN** das Beitrittsdatum in der Datenverwaltung auf den 2.1. geändert wird
- **THEN** ist das Abo inkonsistent

#### Scenario: Beitrittsdatum geleert
- **WHEN** beim einzigen Mitglied eines laufenden Abos das Beitrittsdatum geleert wird
- **THEN** ist das Abo inkonsistent

#### Scenario: Gleicher Tag
- **WHEN** Aktivierung und frühester Beitritt auf denselben Tag fallen
- **THEN** ist das Abo nicht inkonsistent

#### Scenario: Weitere Person tritt später bei
- **GIVEN** ein Abo mit Bestandteil und erstem Beitritt am 1.1.
- **WHEN** eine zweite Person am 1.6. beitritt
- **THEN** ist das Abo nicht inkonsistent

#### Scenario: Künftiger Bestandteil
- **WHEN** ein Bestandteil erst in einem Monat beginnt und noch niemand beigetreten ist
- **THEN** ist das Abo nicht inkonsistent

### Requirement: Tägliche Meldung inkonsistenter Abos
Das System SHALL täglich ab 6 Uhr alle inkonsistenten Abos melden, jene mit der ältesten Aktivierung zuerst, je Abo mit Hauptbezüger:in, betroffenen Bestandteilen samt Aktivierungsdatum, frühestem Beitritt und Link auf das Abo in der Datenverwaltung. Ein Abo MUST täglich gemeldet werden, bis es korrigiert ist. Ohne Fall MUST NOT eine Mail versendet werden. Empfänger sind die Personen mit «Meldung inkonsistenter Abos erhalten».

#### Scenario: Zwei betroffene Bestandteile
- **GIVEN** ein Abo mit zwei Bestandteilen ab 1.1. und einem ab 1.7., frühester Beitritt am 1.3.
- **WHEN** die Meldung im August läuft
- **THEN** nennt die Mail das Abo einmal, mit den zwei Bestandteilen vom 1.1.

#### Scenario: Ohne Beitritt
- **WHEN** ein gemeldetes Abo keinen Beitritt hat
- **THEN** steht in der Mail «kein Beitritt» statt eines Datums

#### Scenario: Korrigiert
- **GIVEN** ein gemeldetes Abo
- **WHEN** das Beitrittsdatum berichtigt wird
- **THEN** fehlt es in der nächsten Meldung

### Requirement: Protokoll der Abomeldung
Das Ergebnis im Protokoll SHALL die Anzahl inkonsistenter Abos und Empfänger nennen, der Ablauf jedes Abo mit seiner Id. Namen und E-Mail-Adressen MUST in beiden fehlen.

#### Scenario: Ein Abo gemeldet
- **WHEN** ein Abo an zwei Personen gemeldet wurde
- **THEN** nennt das Ergebnis ein Abo und zwei Empfänger, der Ablauf die Id des Abos
