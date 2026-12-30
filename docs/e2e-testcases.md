# E2E-Test-Abdeckung

Überblick über die Funktionalitäten, die durch die Playwright-E2E-Tests (`e2e/tests/`) abgedeckt
sind — gruppiert nach Funktionsblock. Es geht hier bewusst **nicht** um die genauen Abläufe oder
Assertions, sondern um einen schnellen Überblick, was grob getestet wird.

> Diese Datei aktuell halten, wenn sich die Testabdeckung ändert — insbesondere beim Hinzufügen
> neuer Testfälle. Implementierungs-Fallstricke siehe [e2e-reference.md](e2e-reference.md).

---

## Registrierung & Mitgliedschaft

- **Signup-/Abo-Wizard** (`test_registration.py`, plus implizit über das `member_context`-Fixture
  in jedem Member-Test): kompletter Anmeldeflow — Personendaten, Abo-Bestandteile, Depotwahl,
  Startdatum, Co-Member, Beitrittserklärung (seit juntagrico 2.1), Anteilscheine,
  Zusammenfassung, Welcome-Seite.
- **Eingeloggt nach Signup**: gültige Session und korrekt befülltes Profil direkt nach der
  Registrierung.
- **Anmeldung mit Probeabo** (`test_signup_variants.py`): Der Schritt "Mitglied werden" und der
  Anteilschein-Schritt erscheinen nicht; nach der Anmeldung zeigt das Profil
  "kein Mitglied" statt einer beantragten Mitgliedschaft.
- **Anmeldung mit Mitbezüger/in** (`test_signup_variants.py`): Mitbezügerin erfassen
  zusammen mit einem Probeabo; sie erscheint in der Zusammenfassung und erhält eine
  Einladung per Mail. Deckt den Absturz der Zusammenfassung bei übersprungenem
  Anteilschein-Schritt ab (juntagrico-Fix, Backport `SummaryView`).
- **Mitgliedschaft kündigen** (`test_membership_cancel.py`): Auf der gemeinsamen Kündigungsseite
  (`/my/cancellation`, seit juntagrico 2.1) wird die Kündigung der Mitgliedschaft abgewiesen, solange
  ein behaltenes Abo sie erfordert; die Mitgliedschaft bleibt ungekündigt.
- **Mitgliedschaft beantragt**: Nach dem Signup zeigt das Profil die Mitgliedschaft als beantragt
  (Beitrittserklärung).

## Profil & Passwort

- **Profil bearbeiten** (`test_profile.py`): Telefonnummer ändern, Persistenz über Reload; Name und
  E-Mail als (deaktivierte) Felder vorhanden.
- **Passwort ändern** (`test_z_password.py`): Passwortwechsel und anschliessender Login mit dem
  neuen Passwort in frischem Browser-Kontext. (Läuft als letzter Test — `z`-Präfix.)

## Einsätze / Jobs

- **Job-Anmeldung** (`test_jobs.py`): Job-Detail (Titel, Zeit, Beschreibung), Anmeldung erhöht
  belegte Slots.
- **Einsatz melden** (`test_assignment_request.py`): Mitglied meldet einen geleisteten Einsatz.
- **Gemeldete Einsätze beurteilen** (`test_admin_assignment_request.py`): verantwortliche Person
  bestätigt bzw. lehnt eine Meldung ab; geprüft werden der Wechsel von der offenen Liste ins
  Archiv, die Anrechnung (Verlinkung auf den erzeugten Einsatz) nur bei Bestätigung sowie
  Entscheid und Rückmeldung in der Sicht des Mitglieds.
- **Tätigkeitsbereiche** (`test_areas.py`): Bereichsliste und -detail, Bereich beitreten und wieder
  verlassen.

## Abo, Depot & Anteilscheine (Member-Sicht)

- **Depot-Details** (`test_depot.py`): Depot-Detailseite mit Abschnittslabels und konkretem
  Depot-Namen.
- **Anteilscheine** (`test_shares.py`): zusätzlichen Anteilschein bestellen, Status „unbezahlt“.
- **Eigene Rechnungen** (`test_bills.py`): Menüeintrag „Rechnungen“ im Benutzermenü,
  Aufruf der eigenen Rechnungsliste über das Menü, Aufbau der Rechnungstabelle (für das
  frisch angemeldete Testmitglied leer). Am verrechneten Mitglied
  aus den Testdaten — Sitzung über den Impersonate-Link der Rechnungszeile übernommen —
  zusätzlich: freigegebene Rechnung in der Liste, Detailseite mit offenem Betrag und
  QR-Einzahlungsschein, Bezug des Rechnungs-PDFs.

## Kontakt & E-Mail

- **Kontaktformular** (`test_contact.py`): Nachricht senden, Zustellung via MailHog verifiziert;
  Organisationsadresse auf der Kontaktseite sichtbar.

## Konfiguration & Templates (GartenBerg-spezifisch)

- **Konfiguration** (`test_config.py`): Anteilscheinpreis (750), Probe-Mitgliedschaft ohne
  Pflicht-Anteilschein, Bankverbindung, Organisationsadresse.
- **Custom-Templates** (`test_templates.py`): Statistik-/Plausible-Snippet (`base.html`),
  Signup-Template (Probe-Mitgliedschaft, Probe-Abo-Preise, Statuten-/Betriebsreglement-Links),
  Custom-Intro auf der Startdatum-Auswahl.

## Administration (Admin-Sicht)

- **Mitglieder & Abos** (`test_admin_subscription.py`): Mitgliederliste mit Admin-Edit-Links,
  jüngste und ausstehende Abo-Änderungen.
- **Ausgeliehene Anteilscheine** (`test_admin_shares.py`): Flag «Ausgeliehen» im Admin setzen; die
  Listen «Aktive» und «Gekündigte Anteilscheine» zeigen es und lassen sich nach der Spalte sortieren
  und filtern. Rechte und übrige Listen sind in `gartenberg/tests/test_share_loan.py` abgedeckt.
- **Mitgliedschaftsjahre** (`test_admin_shares.py`): Aktivierungsdaten von Mitgliedschaften im Admin ändern;
  die Liste «Aktive Anteilscheine» zeigt die Jahre bis heute, sortiert sie nach Zahlenwert (auch mit
  leeren Zellen) und filtert danach. Berechnung, massgebende Mitgliedschaft und übrige Listen sind in
  `gartenberg/tests/test_membership_years.py` abgedeckt.
- **Impersonation** (`test_admin_impersonate.py`): Admin übernimmt eine Mitglieder-Session und
  beendet sie wieder.
- **Wiederkehrende Einsätze** (`test_admin_jobs.py`): Admin legt einen wiederkehrenden Job an,
  Member findet ihn und meldet sich an.
- **Wert einer Zuweisung** (`test_admin_assignment_amount.py`): Im Zuweisungs-Inline eines Jobs wird
  der Wert -2 mit Fehlermeldung abgelehnt; die Korrektur auf 2 wird gespeichert. Der ganze Wertebereich
  (0 < Wert ≤ 10, alle drei Admin-Masken, abgesagte Jobs, Koordinatoren) ist in
  `gartenberg/tests/test_assignment_amount.py` abgedeckt.
- **Einsatz-Teilnehmerliste** (`test_admin_jobs_participants.py`): Adminmenü-Eintrag führt auf die
  Liste der künftigen Einsätze; eingeschriebene Person mit Name und E-Mail in der Zeile ihres
  Einsatzes, Hinweis bei Einsätzen ohne Anmeldungen, Einschränkung auf Tätigkeitsbereich und auf
  einzelne Einsatzart.
- **Einsatzübersicht** (`test_admin_assignments.py`): «E-Mails unter 100 % kopieren» kopiert genau
  die Adressen der nicht deaktivierten Abos unter 100 %, berücksichtigt den Schalter für Mitbezüger/innen und ist ohne
  Treffer deaktiviert.
- **Arbeitseinsätze nachholen** (`test_admin_catch_up.py`): Über das Menü auf die Seite «Nachholen», zwei
  Nachholeinsätze für eine Person eintragen; ihr Abo erscheint mit Anzahl, Status und Legende in der Übersicht, der Name
  führt auf die Account-Seite. Die Übersicht lässt sich nach Status sortieren. Jahreszuordnung, Statusregeln, Rechte und Fehlerfälle sind in
  `gartenberg/tests/test_catch_up.py` abgedeckt.
- **Arbeitseinsätze im Jahresvergleich** (`test_admin_year_comparison.py`): Über das Menü öffnen; vorausgewählt sind das
  Vorjahr und das laufende Jahr, die Tabelle zeigt zwölf Monate. Ein neu erfasster Einsatz erhöht Plätze, laufendes Total
  und Gesamttotal; danach andere Jahre vergleichen. Zählregeln, Rechte und ungültige Jahre sind in
  `gartenberg/tests/test_year_comparison.py` abgedeckt.
- **Verfrühte Arbeitseinsätze** (`test_admin_early_assignments.py`): Einen Einsatz vor Abobeginn erfassen, die Seite über das
  Menü öffnen, den offenen Einsatz mit Link auf die Datenverwaltung wiederfinden und den Nachtrag bestätigen; danach stehen
  Status, Zeitpunkt und Name. Regeln an den Randtagen, Rechte, überholte Bestätigungen und tägliche Mail sind in
  `gartenberg/tests/test_early_assignments.py` abgedeckt.
- **Kennzahlen** (`test_admin_key_figures.py`): «Jahreskennzahlen», «Aboverlauf» und «Anteilscheinverlauf» über das Menü
  öffnen, Schnellwahl und eigener Zeitraum. Die Tests lesen das gezeichnete Diagramm aus Chart.js aus (Werte wie in der
  Tabelle, Achse, Legende, Tooltip, gestrichelter Zwischenstand, keine Konsolenfehler) und schützen damit vor Breaking
  Changes bei Chart.js-Updates. Zählregeln und Rechte sind in `gartenberg/tests/test_key_figures.py` abgedeckt.
- **Tellidepot** (`test_admin_tellidepot.py`): Ein Abo ins Depot «Aarau Telli» verschieben, die Seite über das Menü öffnen,
  das Eintragen im Chat bestätigen, nach geänderter Mobilnummer die neue Nummer bestätigen und nach dem Zurückverschieben
  das Austragen. Abgleichsregeln, Rechte, überholte Bestätigungen und tägliche Mail sind in
  `gartenberg/tests/test_tellidepot.py` abgedeckt.
- **Kontaktsync** (`test_admin_contact_sync.py`): Gegen einen Brevo-Stub (`e2e/brevo_stub.py`): Hinweis ohne Einrichtung,
  Brevo-Konto in der Datenverwaltung erfassen, die Seite über das Menü öffnen, blockierter Kontakt mit Listennamen und Link,
  Vorschau des Abgleichs über den Knopf bei den Aufgabenläufen starten und ihren Ablauf prüfen. Abgleichsregeln, Fehlerfälle,
  Rechte und Mails sind in `gartenberg/tests/test_brevo_*.py` abgedeckt, das Starten von Aufgaben in `test_jobs.py`.
- **Abo-Export** (`test_admin_subscription_export.py`): Export-Button auf der Abo-Übersicht
  (`/manage/subscription`); Download einer CSV-Datei `abos-YYYY-MM-DD.csv` mit UTF-8-BOM, der
  erwarteten Kopfzeile und je Zeile einer Abo-Id.
- **Depot-Listen** (`test_admin_list.py`): Depot-Listen erzeugen und abrufen.
- **Hofprodukte Mengen Übersicht** (`test_admin_list.py`): Nach dem Erzeugen ist die Liste in der
  Listenübersicht verlinkt; das PDF enthält Titel, Stichtag und die Spalten Produkt, Produktgrösse und Anzahl,
  aber kein Gemüse. Zählung und Sortierung sind in `gartenberg/tests/test_depot_lists.py` abgedeckt.
- **Absenz auf der Depotliste** (`test_depot_list_absence.py`): Im Admin beim Abo eine Absenz
  (Abo-Unterbruch, z.B. Ferienstopp) erfassen; das Abo fehlt danach auf der Depotliste zum Stichtag,
  ein Abo ohne Absenz bleibt drauf. Der PDF-Inhalt wird mit `pypdf` geprüft.
- **E-Mail-Versand** (`test_admin_mail.py`): realer Mailversand inkl. Regressionsschutz für den
  `EmailAuditMiddleware` (Eintrag im EmailAuditLog). Zusätzlich Versand an eine Abokategorie:
  Feld «Kategorien» wählbar, Versand erreicht die Bestätigungsseite und die
  Gruppe «Abo-BezieherInnen nach Abokategorie» steht im Audit-Log.
- **Beobachtete E-Mail-Adressen** (`test_admin_mail.py`): Adresse im Admin erfassen, Mail über das
  Formular an sie senden; das Protokoll «Mails an beobachtete Adressen» enthält Adresse und Betreff.
  Die Details (To/Cc/Bcc, Fehler, Aufbewahrung) stehen in `gartenberg/tests/test_watched_email.py`.
- **Rechnungen** (`test_admin_billing.py`): anstehende Rechnungen einsehen; kompletter
  Rechnungslauf — Stammdaten (Zahlungsart, Buchhaltungs-Einstellungen, Geschäftsjahr) anlegen,
  Rechnungen erzeugen, freigeben, in den offenen Rechnungen wiederfinden, Zahlung über den
  vollen Betrag verbuchen und den Ausgleich prüfen.
- **SQL-Konsole** (`test_admin_pg.py`): DB-Abfrage über die jpg-Admin-Konsole ausführen. Übersprungen,
  solange die Konsole deaktiviert ist (siehe README).
