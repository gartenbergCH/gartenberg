# Tasks

## 1. Modelle und Admin

- [x] 1.1 Modelle `WatchedEmailAddress` (Adresse normalisiert, unique, Notiz) und `WatchedEmailLog` (inkl. `RETENTION`, `record`) in `gartenberg/models.py`; Migration `0011` via `tooling/docker.sh manage makemigrations`. Prüfung: `manage makemigrations --check` meldet keine Änderungen
- [x] 1.2 Admin in `gartenberg/admin.py`: `WatchedEmailAddressAdmin` (normal editierbar), `WatchedEmailLogAdmin` (nur lesbar, kein Add/Change, Suche nach Adresse/Betreff, Filter Status/Rolle). Prüfung: Admin-Seiten laden

## 2. Mail-Backend

- [x] 2.1 `gartenberg/mail_backend.py` mit `WatchedEmailBackend` (erbt `juntagrico.backends.email.EmailBackend`): `clean_messages` → Abgleich → `send_cleaned_messages`; Status «gesendet»/«Fehler», Logging-Fehler gekapselt und nicht versandverhindernd. Prüfung: Unit-Tests aus 3.1 grün
- [x] 2.2 `EMAIL_BACKEND` in `gartenberg/settings.py` auf das neue Backend; Staging-Dummy-Backend bleibt. Prüfung: Django-Check grün

## 3. Tests

- [x] 3.1 Tests `gartenberg/tests/test_watched_email.py`: To/Cc/Bcc, «Name <adr>» und Gross-/Kleinschreibung, mehrere beobachtete Empfänger, nicht beobachtet, keine beobachteten Adressen, Fehler beim Versand (Status «Fehler», Ausnahme weitergegeben), Fehler beim Schreiben des Logs (Mail geht trotzdem raus), kein Mailtext im Eintrag, Aufbewahrung 90 Tage, doppelte Adresse abgelehnt, Admin-Log nicht änderbar
- [x] 3.2 Whitelist-Test: im DEBUG-Modus gefilterte Adresse erzeugt keinen Eintrag
- [x] 3.3 E2E (optional, ein Fall): Adresse im Admin erfassen, Mail über das Formular an dieses Mitglied senden, Eintrag im Log sichtbar; mit Screenshots. `docs/e2e-testcases.md` ergänzen. Baseline ≈ 2:27, Abbruch deutlich darüber

## 4. Abschluss

- [x] 4.1 README: Abschnitt zum Beobachten von Adressen (Zweck, Admin-Pfad, Datenschutz, 90 Tage)
- [x] 4.2 `tooling/docker.sh test` und `tooling/docker.sh lint` grün
