# Tasks

Jede Gruppe ist eine Etappe mit grünen Tests und eigenem Commit und lässt sich einzeln deployen: Ohne definierte Prozessart startet in der Produktion nichts.

Die Tests zu den Prozessen liegen in `gartenberg/tests/test_processes_*.py` und verwenden eigene kleine Definitionen, nicht den Beispielprozess.

## 1. Stündliche Aufgaben

- [x] 1.1 `hourly_job` in `gartenberg/jobs/`, `JobRun.due_hour` mit Migration und angepasster Sperre, Stunde in der Spalte «Tag» der Aufgabenläufe, unterdrückte Folge-Fehlermails. Prüfung: Tests in `test_jobs.py` zu «Stündliche Ausführung», «Fehlermail einer stündlichen Aufgabe» und «Kein doppelter Lauf»; bestehende Tests der übrigen Arten unverändert grün
- [x] 1.2 `docs/betrieb.md` und README-Eintrag «Aufgabenläufe» um stündliche Aufgaben ergänzen, samt Verhalten nach einem Fehler. Prüfung: Angaben stimmen mit der Spezifikation überein
- [x] 1.3 `JobRun.failure_mail_pending`: nicht versendete Fehlermails beim nächsten Auslösen nachholen, abgebrochene Läufe melden. Prüfung: Tests zu «Fehlermeldung» und «Erste Fehlermail nicht versendet»

## 2. Kern

- [x] 2.1 `definition.py` und `registry.py` mit Prüfung beim Registrieren, geladen in `GartenbergConfig.ready()`. Prüfung: Tests zu «Fehlerhafte Definition» (doppelter Schritt, unbekannte und nicht vorangehende Voraussetzung, nicht definierte Mail, doppelte Prozessart), Meldung nennt Prozessart und Schritt
- [x] 2.2 Modelle `Process`, `ProcessStep` und `ProcessMail` mit den zwei Berechtigungen und der Migration. Prüfung: `test_migrations.py` grün; Tests zu doppeltem Schlüssel und dazu, dass sich ein Mitglied mit Prozess in der Datenverwaltung löschen lässt und der Name bleibt
- [x] 2.3 `evaluate()`: Stand, Freigabezeitpunkt und Fälligkeit je Schritt. Prüfung: Tests zu «Freigabe der Schritte», «Bedingte Schritte», «Fälligkeit» und «Geänderte Definition», auch am Tageswechsel in Schweizer Zeit
- [x] 2.4 `reconcile()`: Erkennung, Abschluss, Abbruch bei Wegfall, nicht auffindbarer Gegenstand. Prüfung: Tests zu «Automatische Erkennung», «Abschluss und Abbruch» und «Nicht auffindbarer Gegenstand»; ein Abgleich ohne Änderung schreibt nichts
- [x] 2.5 `can_manage()` in `access.py` und die Handlungen Erledigen, Angaben speichern, Wieder öffnen, eigene Frist, Zuweisen, Abbrechen, Löschen. Prüfung: Tests zu den gleichnamigen Anforderungen, zu «Hindernis» und «Gleichzeitige Bearbeitung» (zwei Verbindungen, `TransactionTestCase`); Superuser ohne Zuweisung ist nicht wählbar

## 3. Automatischer Start und Beispielprozess

- [x] 3.1 Abgleichen und Starten in `automation.py`, registriert als `processes-update`. Prüfung: Tests zu «Stündliche Aufgabe», «Automatischer Start», «Fehler bleiben begrenzt» und «Nicht auffindbarer Gegenstand»; kein Name im Protokoll, keine Mail
- [x] 3.2 Vorschau von `processes-update`. Prüfung: Test zu «Neue Prozessart prüfen», Tabellen danach unverändert, der Ablauf ist vorhanden
- [x] 3.3 `types/example.py` ohne Mail, Variable `JUNTAGRICO_EXAMPLE_PROCESS` in `settings.py`, beiden Compose-Dateien und der Tabelle in `docs/betrieb.md`; `tooling/demo-start.sh` legt passende Mitglieder und eine Gruppe mit beiden Berechtigungen an. Prüfung: Test, dass er ohne die Variable nicht registriert ist; in der Demo startet «Jetzt ausführen» mindestens einen Prozess

## 4. Seiten

- [x] 4.1 View-Mixin, Template-Tag und Menüpunkt auf Basis von `access.py`. Prüfung: Tests zu «Zugriff nur mit ausdrücklicher Zuweisung» für jede Route, auch POST, mit Superuser mit und ohne Zuweisung, deaktiviertem Mitglied und ohne Anmeldung; der Test erfasst später ergänzte Routen von selbst
- [x] 4.2 `diagram.py` und Seite «Abläufe». Prüfung: Tests zu «Ablaufdiagramme», Anordnung bei Verzweigung, parallelen und unabhängigen Schritten
- [x] 4.3 Übersicht mit Filtern. Prüfung: Tests zu «Übersicht» und «Filter der Übersicht»; gleiche Zahl Abfragen bei 2 und 20 Prozessen derselben Art; ein fehlerhafter Prozess verhindert die Seite nicht
- [x] 4.4 Ansicht eines Prozesses mit allen Handlungen, noch ohne Mailformular. Prüfung: Tests zu «Ansicht eines Prozesses», Eingabe bleibt bei Fehlern erhalten, GET auf Handlungen wird abgewiesen
- [x] 4.5 README: Abschnitt «Neue Funktionen», «Prozesse bearbeiten» in der Tabelle der Berechtigungen mit dem Hinweis, dass Superuser eine Zuweisung brauchen. Prüfung: Angaben stimmen mit den Spezifikationen überein
- [x] 4.6 `e2e/pages/admin_processes_page.py` und `e2e/tests/test_admin_processes.py` (vorher `e2e/conftest.py` lesen): stündliche Aufgabe starten, Prozess zuweisen, Angaben erfassen, entscheiden, Abschluss; Diagrammseite. Screenshots an den Schlüsselmomenten. Prüfung: Test grün, allein und zweimal hintereinander
- [x] 4.7 In der Demo Übersicht, Prozess und Diagramm am Bildschirm und in Handybreite durchsehen. Prüfung: Screenshots ohne abgeschnittene oder überlappende Inhalte

## 5. Mails

- [ ] 5.1 Variablen in `mails.py`: Ersetzen, Maskieren, Links, nicht ersetzte finden. Prüfung: Tests zu «Variablen», «Wert mit Sonderzeichen», Zeilenumbruch im Betreff
- [ ] 5.2 Modell `ProcessMailTemplate` mit Migration, Editor-Profil `gartenberg.process_mail` in `settings.py`, Admin für die Vorlagen mit Liste der Variablen, Anlegen über `post_migrate`. Prüfung: Tests zu «Vorlagen in der Datenverwaltung», «Grafischer Editor» (Skript entfernt) und abgewiesener unbekannter Variable; zweites `migrate` ändert keine Vorlage
- [ ] 5.3 Beilagen: Modell `ProcessMailAttachment` mit Migration, Prüfung beim Hochladen, Inline an der Vorlage, Route zum Herunterladen. Prüfung: Tests zu «Beilagen einer Vorlage», «Zulässige Beilagen» und «Ohne Zugriff», Umlaute im Dateinamen, nur Leserecht; die Liste der Vorlagen lädt keine Inhalte
- [ ] 5.4 Mailformular in der Ansicht des Prozesses und Versand mit HTML- und Textfassung und Beilagen. Prüfung: Tests zu «Mail vorbereiten», «Beilagen beim Versand», «Keine unvollständigen Mails», «Versand», «Wirkung auf den Schritt» und «Kein falscher oder doppelter Versand»; eine beobachtete Adresse erscheint im Protokoll
- [ ] 5.5 Mailschritt im Beispielprozess, E2E-Test erweitern: Vorlage im Editor mit Beilage erfassen, Mail anpassen und versenden. Prüfung: Test, dass der Beispielprozess jede Möglichkeit von `Step` verwendet; E2E-Test grün, Mail in MailHog formatiert und mit Anhang
- [ ] 5.6 README um die Mailvorlagen und `docs/betrieb.md` um das Einführen einer neuen Prozessart (Vorlagen und Beilagen erfassen, Vorschau, zuweisen) ergänzen. Prüfung: Schritte am Beispielprozess durchgespielt

## 6. Meldungen und Gesamtprüfung

- [ ] 6.1 Melden und Löschen, registriert als `processes-report` nach `processes-update`, Template `gartenberg/mails/processes.txt`. Prüfung: Tests zu «Tägliche Aufgabe», «Empfänger der Meldungen», «Inhalt der Meldung», «Wiederholung der Meldungen» und «Aufbewahrung»
- [ ] 6.2 Vorschau von `processes-report`. Prüfung: Test zu «Vorschau», Tabellen und Postausgang danach unverändert
- [ ] 6.3 README: «Meldung nicht zugewiesener Prozesse erhalten» in der Tabelle der Berechtigungen; `docs/betrieb.md`: Wirkung einer fehlenden Zuweisung. Prüfung: Angaben stimmen mit den Spezifikationen überein
- [ ] 6.4 `tooling/docker.sh test`, `lint` und `e2e` ausführen. Prüfung: alle grün, E2E gesamt unter 4 Minuten

## Workflow follow-up

- Nach dem Deployment Schritt 2 des Migration Plan in design.md ausführen.
- In der Produktion das Hochladen einer Beilage von knapp 10 MB prüfen, sobald es die erste Vorlage gibt.
- Danach je Prozess ein eigener Change, als Erstes die Depotänderung, dann die Anteilschein-Kündigung.
