# Spec Delta

## MODIFIED Requirements

### Requirement: Empfänger einer Meldung
Eine Meldung mit eigener Berechtigung SHALL an jedes aktive Mitglied gehen, dem diese am Benutzer oder über eine Gruppe zugewiesen ist, je Person eine eigene Mail. Superuser ohne Zuweisung sowie deaktivierte Mitglieder und Benutzerkonten MUST NOT eine Mail erhalten. Ist niemand zugewiesen, MUST der Lauf ohne Mail erfolgreich sein und das Ergebnis die Berechtigung nennen.

#### Scenario: Zugewiesene Personen
- **GIVEN** Anna hat die Berechtigung am Benutzer, Beat über eine Gruppe
- **WHEN** es etwas zu melden gibt
- **THEN** erhalten beide je eine Mail

#### Scenario: Superuser
- **GIVEN** zwei Superuser, nur einem ist die Berechtigung zugewiesen
- **WHEN** es etwas zu melden gibt
- **THEN** erhält nur dieser eine Mail

#### Scenario: Berechtigung einer anderen Meldung
- **GIVEN** Carla ist nur die Meldung zu Rechnungen zugewiesen
- **WHEN** es unbezahlte Anteilscheine und unbezahlte Rechnungen zu melden gibt
- **THEN** erhält sie nur die Mail zu den Rechnungen

#### Scenario: Niemand zugewiesen
- **WHEN** es etwas zu melden gibt und niemand die Berechtigung hat
- **THEN** wird keine Mail versendet, der Lauf ist erfolgreich, und das Ergebnis nennt die fehlende Zuweisung

