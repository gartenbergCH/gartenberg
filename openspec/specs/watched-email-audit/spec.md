# watched-email-audit Specification

## Purpose

Nachvollziehen, ob bestimmte Personen Mails erhalten: Administrierende erfassen beobachtete E-Mail-Adressen, und jedes versendete Mail an eine dieser Adressen wird als Metadaten-Eintrag protokolliert (ohne Mailtext, 90 Tage Aufbewahrung).

## Requirements

### Requirement: Beobachtete Adressen werden im Admin gepflegt
Administrierende MUST im Django-Admin eine oder mehrere E-Mail-Adressen als «unter Beobachtung» erfassen, ändern und löschen können, optional mit einer Notiz (z. B. Grund). Eine Adresse SHALL nur einmal erfasst werden können, wobei Gross-/Kleinschreibung keine Rolle spielt.

#### Scenario: Adresse erfassen
- **WHEN** eine Administratorin die Adresse `Max@Example.com` erfasst
- **THEN** wird sie gespeichert und ist Teil der beobachteten Adressen

#### Scenario: Doppelte Adresse
- **GIVEN** `max@example.com` ist bereits erfasst
- **WHEN** `MAX@example.com` erfasst werden soll
- **THEN** wird das Speichern mit einer Fehlermeldung abgelehnt

### Requirement: Mails an beobachtete Adressen werden protokolliert
Für jede beobachtete Adresse, die bei einem versendeten Mail als To-, Cc- oder Bcc-Empfänger steht, MUST ein Protokolleintrag mit Zeitpunkt, beobachteter Adresse, Rolle, Absender, Betreff und Versandergebnis geschrieben werden. Das gilt für alle Mails der Anwendung, auch für Systemmails, unabhängig davon, ob sie über das Mail-Formular oder automatisch ausgelöst wurden. Der Abgleich MUST Gross-/Kleinschreibung ignorieren und «Name <adresse>»-Schreibweisen auswerten.

#### Scenario: Beobachtete Adresse als Empfänger
- **GIVEN** `max@example.com` ist beobachtet
- **WHEN** ein Mail mit Betreff «Ernte-Info» an `Max <MAX@example.com>` versendet wird
- **THEN** existiert ein Protokolleintrag für `max@example.com` mit Rolle To, dem Absender und dem Betreff «Ernte-Info»

#### Scenario: Bcc-Empfänger
- **GIVEN** `max@example.com` ist beobachtet
- **WHEN** ein Mail mit `max@example.com` im Bcc versendet wird
- **THEN** existiert ein Protokolleintrag mit Rolle Bcc

#### Scenario: Mehrere beobachtete Empfänger
- **GIVEN** `a@example.com` und `b@example.com` sind beobachtet
- **WHEN** ein Mail an beide gesendet wird
- **THEN** existiert je ein Eintrag pro beobachteter Adresse

#### Scenario: Nicht beobachtete Adresse
- **GIVEN** `c@example.com` ist nicht beobachtet
- **WHEN** ein Mail an `c@example.com` versendet wird
- **THEN** wird kein Protokolleintrag geschrieben

#### Scenario: Keine beobachteten Adressen
- **GIVEN** keine Adresse ist beobachtet
- **WHEN** Mails versendet werden
- **THEN** werden keine Protokolleinträge geschrieben und der Versand ist unverändert

### Requirement: Protokoll enthält nur Metadaten
Ein Protokolleintrag MUST NOT den Mailtext, Anhänge oder die übrigen Empfänger des Mails enthalten.

#### Scenario: Inhalt des Eintrags
- **WHEN** ein Eintrag für ein Mail mit Text, Anhang und weiteren Empfängern geschrieben wird
- **THEN** enthält er keines dieser Daten

### Requirement: Versandergebnis wird festgehalten
Der Protokolleintrag SHALL festhalten, ob der Versand an den Mailserver erfolgreich war. Schlägt der Versand fehl, MUST der Eintrag mit Status «Fehler» und der Fehlermeldung geschrieben werden und der Fehler an den Aufrufer weitergegeben werden, als gäbe es das Protokoll nicht. Wird eine Adresse vom Debug-Whitelist-Filter des juntagrico-Backends entfernt, SHALL kein Eintrag entstehen, da das Mail nicht versendet wird.

#### Scenario: Erfolgreicher Versand
- **WHEN** das Mail an den Mailserver übergeben wurde
- **THEN** hat der Eintrag den Status «gesendet»

#### Scenario: Versand schlägt fehl
- **WHEN** der Mailserver den Versand mit einer Ausnahme ablehnt
- **THEN** hat der Eintrag den Status «Fehler» mit Meldung und die Ausnahme erreicht weiterhin den Aufrufer

#### Scenario: Fehler beim Schreiben des Protokolls
- **WHEN** das Schreiben des Protokolleintrags selbst fehlschlägt
- **THEN** wird das Mail trotzdem versendet

### Requirement: Protokoll ist schreibgeschützt und verfällt
Das Protokoll MUST im Admin nur lesbar sein (kein Anlegen, Ändern), durchsuch- und filterbar nach beobachteter Adresse und Status. Einträge älter als 90 Tage SHALL beim Schreiben eines neuen Eintrags gelöscht werden.

#### Scenario: Altes Protokoll
- **GIVEN** ein Eintrag ist 91 Tage alt
- **WHEN** ein neuer Eintrag geschrieben wird
- **THEN** ist der alte Eintrag gelöscht

#### Scenario: Admin lesen
- **WHEN** eine Administratorin das Protokoll öffnet
- **THEN** kann sie nach Adresse suchen, aber keine Einträge anlegen oder ändern
