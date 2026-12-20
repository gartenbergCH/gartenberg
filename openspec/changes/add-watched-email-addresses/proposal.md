# Proposal

## Why

Wir fragen uns immer wieder, ob bestimmte Personen ein Mail erhalten haben oder nicht. Das bestehende E-Mail-Audit-Log (`EmailAuditLog`) hält nur fest, dass jemand über das Mail-Formular eine *Empfängergruppe* angeschrieben hat – nicht, wer tatsächlich als Empfänger im Versand stand. Systemmails (Benachrichtigungen, Passwort-Reset, Abo-Mails usw.) tauchen gar nicht auf. Die Frage «Hat Person X dieses Mail bekommen?» lässt sich damit nicht beantworten.

## What Changes

- Neu: Liste **beobachteter E-Mail-Adressen**, im Admin pflegbar (eine oder mehrere Adressen, optional mit Notiz). Es werden bewusst *nicht* alle Adressen protokolliert.
- Neu: Für jedes Mail, das an eine beobachtete Adresse geht (To, Cc oder Bcc), wird ein Eintrag im Admin-Protokoll geschrieben: Zeitpunkt, beobachtete Adresse, Rolle (To/Cc/Bcc), Absender, Betreff, Ergebnis des Versands (gesendet / Fehler). Kein Mailtext, keine Anhänge, keine anderen Empfänger.
- Die Erfassung hängt am Versand selbst (eigenes Mail-Backend, das das juntagrico-Backend erweitert), damit auch Systemmails und alle Mails aus juntagrico-Mailern erfasst werden – nicht nur das Formular.
- Protokolleinträge verfallen nach 90 Tagen (wie `ApiAccessLog`), da sie personenbezogen sind.
- Das bestehende `EmailAuditLog` und seine Middleware bleiben unverändert.

## Capabilities

### New Capabilities
- `watched-email-audit`: Pflege beobachteter E-Mail-Adressen und Protokollierung jedes Mailversands an diese Adressen.

### Modified Capabilities

(keine – das bestehende Audit-Log hat noch keine Spec und bleibt unverändert)

## Impact

- `gartenberg/models.py`: neue Modelle `WatchedEmailAddress`, `WatchedEmailLog` + Migration `0011`.
- `gartenberg/admin.py`: zwei neue ModelAdmins (Log schreibgeschützt).
- Neues Modul `gartenberg/mail_backend.py`; `EMAIL_BACKEND` in `gartenberg/settings.py` zeigt darauf.
- Tests (`gartenberg/tests/`), E2E-Doku `docs/e2e-testcases.md` falls ein E2E-Fall dazukommt, README-Hinweis.
- Datenschutz: Adresslisten und Log enthalten personenbezogene Daten; Zugriff nur über den Admin, Aufbewahrung 90 Tage.
- Auf Staging (`JUNTAGRICO_STAGING=1`, Dummy-Backend) wird nichts protokolliert, da kein Mail versendet wird.
