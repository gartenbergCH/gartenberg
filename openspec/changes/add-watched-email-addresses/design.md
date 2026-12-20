# Design

## Ansatz: eigenes Mail-Backend

`EmailAuditMiddleware` sieht nur die Formular-POSTs und die Empfängergruppen, nicht die aufgelösten Adressen; Systemmails umgeht sie komplett. Der einzige Punkt, an dem alle Mails samt Empfängern vorbeikommen, ist das Mail-Backend. Neu: `gartenberg/mail_backend.py` mit `WatchedEmailBackend(juntagrico.backends.email.EmailBackend)`, gesetzt als `EMAIL_BACKEND`.

- `send_messages(msgs)` ruft zuerst `self.clean_messages(msgs)` (juntagrico: Debug-Whitelist, From-Filter), schreibt danach – nur für wirklich versendete Mails – die Einträge und gibt dann `send_cleaned_messages(cleaned)` weiter (beides existiert in juntagrico 2.1.3, `.reference-src/juntagrico/juntagrico/backends/email.py`). So wird `clean_messages` nicht doppelt ausgeführt.
- Ergebnis: Erfolg → «gesendet»; Ausnahme → Einträge mit «Fehler» + Meldung, Ausnahme wird erneut ausgelöst. Der Eintrag wird *nach* dem Versand geschrieben (Status bekannt). Alternative «vorher schreiben, dann Status updaten» verworfen: mehr Schreibzugriffe, kein Mehrwert.
- Das Logging ist in `try/except` gekapselt (wie die Middleware): ein Logging-Fehler darf nie den Versand verhindern; er wird mit `logging` gemeldet.
- Das Backend wird mit `smtp.EmailBackend` pro Connection genutzt; ein Mail an N Empfänger ergibt höchstens (Anzahl beobachteter Adressen) Einträge.

## Datenmodell (Migration `0011`)

- `WatchedEmailAddress`: `address` (EmailField, nur kleingeschrieben gespeichert, in `save()`/`clean()` normalisiert, unique), `note` (Text, optional), `created`.
- `WatchedEmailLog`: `timestamp` (db_index), `address` (CharField, die beobachtete Adresse als Text – kein FK, damit das Log beim Entfernen der Beobachtung lesbar bleibt), `role` (to/cc/bcc), `sender`, `subject` (gekürzt auf 500), `status` (sent/error), `error` (Text), mit `RETENTION = 90 Tage` und `record(...)`, das alte Einträge beim Schreiben löscht (wie `ApiAccessLog`).

## Abgleich

Pro Versand: Menge der beobachteten Adressen einmal laden (eine Abfrage, nur wenn `messages` nicht leer); je Nachricht To/Cc/Bcc durch `extract_email` (aus juntagrico) und `.lower()` normalisieren. Ohne beobachtete Adressen keine weiteren Abfragen. Eine Adresse, die in mehreren Rollen derselben Nachricht steht, erzeugt einen Eintrag je Rolle.

## Entscheidungen / Annahmen

- Aufbewahrung 90 Tage: Annahme in Analogie zu `ApiAccessLog`; Wert über `RETENTION` leicht änderbar.
- Zugriff: Superuser-Rechte nicht erzwungen; normale Admin-Modellberechtigungen (Log: nur Ansicht). Dass die Beobachtungsliste und das Log personenbezogen sind, wird im README vermerkt.
- Das bestehende `EmailAuditLog` bleibt unverändert; die beiden Protokolle haben verschiedene Fragestellungen (wer hat wen als Gruppe angeschrieben vs. ging Mail an Adresse X).
- Batch-Backends von juntagrico werden nicht verwendet; falls später eingeführt, müsste die Vererbung angepasst werden.
- Auf Staging (Dummy-Backend) entsteht kein Eintrag; in DEBUG mit Whitelist nur für wirklich versendete Adressen.

## Risiken

- Fehler im Backend betreffen den gesamten Mailversand → Logging strikt gekapselt, Tests für Fehlerpfad.
- Neues juntagrico-Release könnte `clean_messages`/`send_cleaned_messages` ändern → Test gegen echtes Backend (locmem-Variante) fängt das bei Bump ab.
