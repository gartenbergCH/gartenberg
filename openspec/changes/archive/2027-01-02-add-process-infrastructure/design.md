# Design

## Context

Motivation siehe proposal.md. Befunde aus gartenberg-dashboard (UC-011 bis UC-023, ADR-005, ADR-008), juntagrico 2.1.3 und diesem Repo:

- Das Dashboard kommt ohne Workflow-Engine aus: Jeder Schritt nennt seine Voraussetzungen, eine Klasse je Prozessart liefert Kandidaten, Erkennung, Fälligkeiten und Wegfall. Das Modell trägt. Gewachsen sind aber Sonderfelder: 14 Angaben je Schrittdefinition, 18 Felder je Schritt und Spalten wie `probe_ende` oder `nachzuholende`, die nur eine Prozessart braucht.
- Zweig, «bedingter» Schritt, «ersetzter» und «entfallender» Schritt sind dort vier Mechanismen für dieselbe Frage: Gilt dieser Schritt in diesem Prozess?
- Kein Schritt der sieben Prozesse hat mehr als eine Mail. Manche Mails erledigen den Schritt, andere (Mahnung, Nachfrage) nicht.
- Ein grosser Teil des Dashboards behandelt Ausfälle der Gartenberg-API. Hier liegen die Daten in derselben Datenbank.
- `has_perm` und `perms` in Templates sind für Superuser immer wahr. `members_with_permission` (`gartenberg/jobs/recipients.py`) fragt die Zuweisung ab.
- Das Adminmenü erscheint für alle, jeder Eintrag prüft sein Recht selbst.
- juntagrico bringt TinyMCE über `djrichtextfield` mit, samt `sanitize_html` (nh3), dessen Elemente genau zur Standard-Werkzeugleiste passen. Das Widget funktioniert auch in der Datenverwaltung.
- Der Cronjob des Hostings löst stündlich aus (`remind_members` ruft `run_due_jobs` auf). `gartenberg/jobs` kennt nur tägliche, wöchentliche und monatliche Aufgaben; die Sperre ist `Unique(job, due_date)` mit einem Datum ohne Stunde.
- `EmailBuilder` kann nur Text. HTML-Mails baut juntagrico in `forms/email.py` mit `Config.mail_template()`, `mails/email.txt` und `EmailHtmlParser`.
- `MailTemplate` von juntagrico gehört zur Rundmail (freier Name, Django-Template-Code) und passt nicht.

## Goals / Non-Goals

**Goals:** Alle sieben Prozesse lassen sich später ohne Änderung der Tabellen und der Ablauflogik definieren. Ein neuer Prozess ist ein Modul mit Definition und Tests.

**Non-Goals:** Abläufe in der Oberfläche bearbeiten, allgemeine Workflow-Engine, Start von Hand, erzeugte Beilagen (etwa ein PDF je Mitglied), Import aus dem Dashboard.

## Decisions

### Paket `gartenberg/processes/`

```
definition.py   ProcessDefinition, Step, Outcome, Condition, StepMail, Info, Start, Context; Prüfung
registry.py     Verzeichnis der Prozessarten, register()
engine.py       evaluate(), reconcile() und die Handlungen
automation.py   stündliche und tägliche Aufgabe mit Vorschau
mails.py        Variablen, Vorbereiten, Versand
mail_admin.py   Mailvorlagen und Beilagen in der Datenverwaltung
diagram.py      Anordnung für das SVG
presentation.py was die Seiten zu einem Prozess zeigen
access.py       Zugriff
views.py, forms.py, urls.py
types/          je Prozessart ein Modul; vorerst nur example.py
```

Registriert wird wie bei den Aufgaben ausdrücklich an einer Stelle (`gartenberg/processes/types/__init__.py`), geladen in `GartenbergConfig.ready()`. Bibliotheken wie django-viewflow verworfen: Sie bringen eigene Modelle, Oberfläche und BPMN-Begriffe mit und ersparen die fachlichen Regeln nicht.

### Definition eines Prozesses

```python
class ProcessDefinition:
    key, label: str
    steps: tuple[Step, ...]
    variables: dict[str, Variable]                 # zusätzliche Mailvariablen

    def candidates(self) -> Iterable[Start]        # Start(key, subject_id, member, data)
    def subjects(self, ids) -> Mapping[int, object]  # Abos, Anteilscheine, ... gesammelt; nicht auffindbare fehlen
    def obsolete(self, ctx) -> str | None          # Grund, falls der Anlass weggefallen ist
    def info(self, ctx) -> list[Info]              # Bezeichnung, Wert, optional Link

Step(key, label, description,
     after=(),            # Voraussetzungen
     condition=None,      # Condition(label, test(ctx)); outcome_is('entscheid', 'ja') als Kurzform
     due=None,            # due(ctx) -> date | None; None: 7 Tage nach Freigabe; no_due: nie
     detect=None,         # detect(ctx) -> bool
     manual=True,         # von Hand erledigbar
     outcomes=(),         # Outcome(key, label, note_required=False)
     form=None,           # Django-Formular für eigene Angaben, erhält ctx
     obstacle=None,       # obstacle(ctx) -> str | None
     mail=None,           # StepMail(key, label, completes=True)
     info=None, links=None)
```

- **Übergänge** ergeben sich allein aus `after` und `condition`. `Condition` ersetzt die vier Mechanismen des Dashboards; das `label` steht im Diagramm.
- **Prüfungen** gibt es an drei Stellen: `detect` (ist es schon erledigt?), `obstacle` (darf es schon erledigt werden?), `form` (sind die Angaben gültig?).
- **Ausgänge** decken Entscheide und Ausnahmen ab. `manual=False` mit einem Ausgang `note_required=True` ist «Auszahlung nicht möglich».
- `Context` bündelt Prozess, Gegenstand, erfasste Schritte, Mailvermerke und den heutigen Tag. Alle Funktionen sind reine Abfragen ohne Schreibzugriff.
- Voraussetzungen müssen weiter oben in `steps` stehen. Das schliesst Kreise aus und macht die Reihenfolge lesbar.

Gegenprobe an den schwierigsten Stellen des Dashboards:

| Fall | Umsetzung |
| --- | --- |
| Probeabo: Verlängern oder beenden | `outcomes` und zwei Schritte mit `outcome_is` |
| Mahnung: wiederholt, 14 Tage Frist | `StepMail(completes=False)`, `due` liest den letzten Mailvermerk |
| Mahnung nur bei neuer Rechnung | Rechnungen in `data`; `candidates()` schliesst bereits enthaltene aus, Schlüssel aus Mitglied und neuester Rechnung |
| Erneute Kündigung nach Rückzug | Schlüssel aus Abo und Kündigungsdatum |
| Ausgeliehener Anteilschein: Rücknahme statt Auszahlung | zwei Schritte mit gegenteiliger `condition` |
| Nachholen im Folgejahr | Formularfeld, ohne Erledigen gespeichert; `condition` und `due` anderer Schritte lesen es |
| Einzahlung ohne Zahlungsdatum nur mit Begründung | Formular prüft mit `ctx` |
| «Gekündigt auf» fehlt | `obstacle` am Mailschritt |

### Tabellen

```
Process              type, key, subject_id, member (SET_NULL), member_name, data (JSON),
                     assignee (Member, SET_NULL), status (running/completed/aborted), started_at, ended_at, end_reason,
                     start_reported_at, abort_report_pending
                     Unique(type, key)
ProcessStep          process, key, label, completed_at, completed_by (SET_NULL), completed_by_name,
                     source (manual/auto/mail), outcome, note, data (JSON), custom_due
                     Unique(process, key)
ProcessMail          process, step_key, sent_at, sent_by (SET_NULL), sent_by_name, subject, attachments (JSON, nur Namen)
ProcessMailTemplate  key (unique), subject, body
ProcessMailAttachment  template (CASCADE), name, content_type, size, content (Binary)
```

- **Der Stand eines Schritts wird nicht gespeichert**, sondern aus Definition, Daten und Erledigungen berechnet, wie bei `DepotChange` und `TellidepotChatEntry`. Er kann ihnen so nie widersprechen, und geänderte Definitionen wirken sofort. `ProcessStep` entsteht erst, wenn es etwas festzuhalten gibt. Der Freigabezeitpunkt ist der späteste Abschluss der Voraussetzungen, sonst der Beginn des Prozesses.
- **`data` als JSON** statt Spalten je Prozessart. Abgefragt wird darin nicht, die Prüfung übernimmt das Formular.
- **`Unique(type, key)`** ist zugleich die Sperre gegen doppelte Starts, wie bei `JobRun`. Den Schlüssel bestimmt die Prozessart.
- `label` am Schritt und die Namenskopien halten beendete Prozesse lesbar, auch wenn Definition, Konto oder Mitglied fehlen. Bei beendeten Prozessen zeigt die Ansicht nur die erfassten Schritte, ohne Diagramm.
- Keines der Modelle ausser der Vorlage mit ihren Beilagen kommt in die Datenverwaltung: Superuser sähen sie dort sonst ohne Zuweisung. `default_permissions = ()` bei `Process`, `ProcessStep` und `ProcessMail`.

### Zugriff

Zwei Berechtigungen an `Process`: `manage_processes` «Prozesse bearbeiten» und `receive_unassigned_processes` «Meldung nicht zugewiesener Prozesse erhalten». Sehen und Bearbeiten sind nicht getrennt: Im Dashboard darf auch jede Person mit Zugang alles, und Zuständige müssen handeln können.

`access.can_manage(user)` prüft über `members_with_permission`, nie über `has_perm`. Ein gemeinsames View-Mixin (ohne Anmeldung zur Anmeldeseite, sonst 403), ein Template-Tag für den Menüpunkt, die Auswahl der Zuständigen und die Meldung verwenden dieselbe Funktion. Der Schutz gilt gegen versehentlichen Zugriff: Ein Superuser kann sich die Berechtigung selbst zuweisen.

### Abgleich

`evaluate(ctx)` berechnet je Schritt Stand und Fälligkeit, ohne zu schreiben. `reconcile(process)` sperrt den Prozess (`select_for_update`), prüft `obsolete`, erledigt erkannte Schritte, bis sich nichts mehr ändert (höchstens so viele Durchgänge wie Schritte), und schliesst fertige ab.

Aufgerufen wird er nach jeder Handlung, in der stündlichen Aufgabe und beim Öffnen von Übersicht und Prozess. Dass ein GET dabei schreibt, ist gewollt: Der Abgleich ist wiederholbar und versendet nichts. Geschrieben wird nur bei einer Änderung, gesperrt erst, wenn `evaluate` eine anzeigt. Neue Prozesse startet nur die stündliche Aufgabe. Scheitert der Abgleich eines Prozesses in der Übersicht, zeigt sie dessen Zeile mit Hinweis und die übrigen normal.

### Handlungen

Jede Handlung läuft in einer Transaktion: sperren, neu beurteilen, prüfen, schreiben, abgleichen. Die Sperre ersetzt die Versionsnummer des Dashboards (ADR-005); nötig war sie dort, weil zwischen Lesen und Schreiben API-Aufrufe lagen. Nicht mehr passende Handlungen lösen `StepNotOpen` aus, die View macht daraus einen Hinweis. Alle sind POST mit Redirect, ausser bei ungültiger Eingabe: Dann erscheint die Seite mit Fehlern und erhaltener Eingabe.

### Mails

- **Variablen** ersetzt ein eigener regulärer Ausdruck. Django-Templates verworfen: Wer Vorlagen pflegt, könnte über Attribute beliebige Daten ausgeben. Werte werden im HTML maskiert, im Betreff roh eingesetzt (ohne Zeilenumbrüche). Eine `Variable` liefert Text oder Link; einen Link setzt das System als `<a>` ein, damit keine Platzhalter in `href` nötig sind.
- **Vorlagen** legt `post_migrate` je definierter Mail leer an, wie `create_api_token`. Anlegen und Ändern des Schlüssels ist in der Datenverwaltung nicht möglich, Löschen nur bei nicht mehr verwendeten. So kann keine Vorlage ins Leere zeigen, und die Liste zeigt, was noch fehlt.
- **Editor** ist `RichTextWidget` mit eigenem Profil `gartenberg.process_mail` und `sanitize_html`, in der Datenverwaltung und am Schritt. Einzahl ergibt sich daraus, dass jede Mail an genau ein Mitglied geht.
- **Versand** nach dem Vorbild von `juntagrico.forms.email`, mit `Config.mail_template()` und der bestehenden Signatur, über das normale Mail-Backend (Whitelist, Protokoll beobachteter Adressen). Reihenfolge in einer Transaktion: sperren, abgleichen, prüfen, versenden, Vermerk schreiben. Der Vermerk folgt erst nach dem Versand: Ein Zurückrollen bei einem Fehler löschte sonst auch den Eintrag im Protokoll beobachteter Adressen, den `watched-email-audit` verlangt. Was die Mail auslöst, gleicht das nächste Öffnen der Seite ab, damit ein Fehler dabei den Vermerk nicht rückgängig macht.
- **Beilagen hängen an der Vorlage** und gehen immer alle mit, ohne Auswahl beim Versand: Sie sind je Mail immer dieselben, und keine soll vergessen gehen. Nicht im Code am Schritt: Merkblätter ändern sich jährlich und sollen ohne Deployment austauschbar sein. Der Vermerk am Schritt nennt die Namen.
- **Ablage in der Datenbank** wie im Dashboard, nicht unter `MEDIA_ROOT`: Die Anwendung verwendet dort bisher nichts, ob das Verzeichnis beim Hosting ein Deployment überlebt, ist nicht bekannt, und im Datenbank-Dump sind die Dateien mitgesichert. Bei wenigen Dateien bis 10 MB ist die Grösse unkritisch. Listen und Formulare laden `content` nie mit (`defer`).
- **Prüfung** beim Hochladen: Endung, Anfangsbytes des Inhalts, Gesamtgrösse. Den Inhaltstyp bestimmt die Endung, nicht der Browser. 10 MB insgesamt, weil Anhänge in der Mail um einen Drittel wachsen und viele Postfächer bei 20 bis 25 MB abweisen.
- **Herunterladen** über eine eigene Route, immer als Anhang statt im Browser geöffnet. Zugriff hat, wer Prozesse bearbeiten oder Vorlagen ansehen darf.
- **Datenverwaltung:** Inline an der Vorlage, Rechte von der Vorlage abgeleitet wie bei `ShareLoanInline`. Ersetzen heisst entfernen und neu hochladen.
- **Doppelter Versand:** Das Formular trägt die Anzahl der bisherigen Mails des Schritts. Stimmt sie nicht mehr, wird abgewiesen.

### Stündliche und tägliche Aufgabe

- `processes-update` (stündlich): abgleichen, dann starten.
- `processes-report` (täglich, Startstunde 6): melden, dann löschen. In `gartenberg/scheduled.py` nach `processes-update` registriert, damit sie im selben Auslösen den frischen Stand meldet.

Getrennt, weil Prozesse im Lauf des Tages aktuell sein sollen, aber niemand stündlich Mails will. Alternative, die Meldung neuer Prozesse ebenfalls stündlich, verworfen: Sie ergäbe über den Tag verteilt viele einzelne Mails.

Jeder Prozess hat seine eigene Transaktion; Fehler werden gesammelt und am Ende als eine Ausnahme mit Ids gemeldet, damit `scheduled-jobs` die Fehlermail versendet.

`start_reported_at` und `abort_report_pending` merken, was noch zu melden ist, und werden erst nach dem Versand gesetzt. So verbinden sie die beiden Aufgaben: Was stündlich oder beim Öffnen der Übersicht entsteht, meldet der nächste Morgen, und bei einem Mailfehler geht nichts verloren. Bei nicht zugewiesenen Prozessen gilt als gemeldet, was mindestens eine Person erhalten hat.

Die Vorschau von `processes-update` führt Abgleich und Start in einer Transaktion aus, die zurückgerollt wird, statt die Regeln ein zweites Mal zu schreiben. Der Ablauf des Laufs darf nicht mit zurückgerollt werden: Seine Zeilen werden gesammelt und nach dem Zurückrollen geschrieben. Die Vorschau von `processes-report` zählt nur.

### Stündliche Aufgaben in `gartenberg/jobs`

`hourly_job(name, label, preview=None)` neben den bestehenden Funktionen. `JobRun` erhält `due_hour` (Standard 0), die Sperre wird `Unique(job, due_date, due_hour)`; für die übrigen Aufgaben bleibt sie damit gleich wirksam. Alternative, `due_date` in einen Zeitpunkt umzuwandeln, verworfen: Tag, Montag und Erster sind Daten, und bestehende Läufe müssten umgerechnet werden. In der Nacht der Zeitumstellung im Herbst fällt ein Lauf aus, weil es die Stunde zweimal gibt; das holt der nächste nach.

Die Fehlermail unterbleibt, wenn auch der vorangehende automatische Lauf derselben stündlichen Aufgabe fehlschlug. Läufe von Hand melden wie bisher immer.

Damit keine Fehlermail verloren geht, merkt sich der Lauf in `failure_mail_pending`, dass sie noch aussteht. Der Vermerk wird zusammen mit dem Fehler geschrieben und erst nach dem Versand gelöscht; `run_due_jobs` holt ausstehende zu Beginn nach, bei allen Arten von Aufgaben. Im Zweifel geht eine Mail doppelt hinaus statt gar nicht. Auch abgebrochene Läufe werden gemeldet, sobald der nächste Start sie abschliesst.

Verworfen: direkt aus `remind_members` aufrufen, ohne Aufgabenlauf. Es fehlten Sperre, Protokoll, Fehlermail und Start von Hand.

### Seiten

```
manage/processes                      Übersicht            process-list
manage/processes/flows                Abläufe              process-flows
manage/processes/attachments/<id>     Beilage herunterladen  process-attachment
manage/processes/<id>                 Prozess              process-detail
manage/processes/<id>/assign|abort|delete                  nur POST
manage/processes/<id>/steps/<key>/complete|save|reopen|due|mail   nur POST
```

Basis ist `juntagrico/manage/base.html` mit Bootstrap 4. Ein Menüpunkt «Prozesse», von dem aus «Abläufe» verlinkt ist.

Das Diagramm ist serverseitig erzeugtes SVG: Spalte ist der längste Weg von einem Anfangsschritt, Zeile die Lage der Voraussetzungen, bei gleicher Lage die Reihenfolge der Definition. Pfeile über mehrere Spalten erhalten dazwischen eine eigene Zeile, damit sie kein Kästchen durchqueren. Mermaid verworfen: zusätzliche JavaScript-Abhängigkeit, und der Stand liesse sich nur über Umwege darstellen. Der Stand steht als Text im Kästchen, nicht nur als Farbe; auf schmalen Bildschirmen scrollt das Diagramm in seinem Rahmen.

### Beispielprozess

`types/example.py` wird nur mit `JUNTAGRICO_EXAMPLE_PROCESS=1` registriert, gesetzt in `compose.yml` und `e2e/compose-e2e.yml`. Ohne ihn liesse sich die Grundlage weder ansehen noch im Browser testen. Er beruht auf Mitgliedern mit einer bestimmten Notiz in den Demodaten und verwendet jede Möglichkeit von `Step` einmal. Django-Tests registrieren zusätzlich eigene kleine Definitionen. Sobald echte Prozesse bestehen, lässt er sich entfernen.

## Risks / Trade-offs

- [Grundlage ohne echten Prozess gebaut, passt später nicht] → Gegenprobe oben; als Erstes folgt ein kleiner Prozess (Depotänderung), danach die Anteilschein-Kündigung als schwierigster.
- [Neue Prozessart startet auf einen Schlag viele Prozesse] → Die Vorschau zeigt sie vorher; `candidates()` muss Altfälle ausschliessen.
- [Nach 24 Monaten oder von Hand gelöscht, Anlass besteht noch] → Der Prozess startet neu. Gewollt beim Löschen von Hand; sonst Sache von `candidates()`.
- [24 zusätzliche Läufe pro Tag im Protokoll] → Der Filter nach Aufgabe besteht, nach 90 Tagen werden sie gelöscht (rund 2200 Zeilen).
- [Neuer Prozess entsteht kurz nach 6 Uhr] → Er steht sofort in der Übersicht, die Mail folgt am nächsten Morgen. Bewusst, damit nicht stündlich Mails hinausgehen.
- [Übersicht gleicht bei jedem Öffnen alle laufenden Prozesse ab] → Erwartet werden einige Dutzend. Gegenstände lädt jede Prozessart gesammelt; ein Test begrenzt die Zahl der Abfragen.
- [Berechneter Stand: Ein Fehler in einer Definition betrifft die Anzeige sofort] → Fehler bleiben auf den einzelnen Prozess begrenzt, Definitionen werden beim Start geprüft.
- [Prozess bleibt gesperrt, solange der Mailserver antwortet] → betrifft nur diesen Prozess.
- [Der Webserver des Hostings begrenzt Uploads unter 10 MB] → Nach dem Deployment mit einer grossen Datei prüfen; sonst beim Hosting anheben lassen oder die Grenze senken.
- [Datenbank-Dump wächst um die Beilagen] → erwartet werden wenige MB.
- [Absturz zwischen Versand und Abschluss der Transaktion] → Die Mail ist versendet, der Schritt offen. Sehr selten, in Kauf genommen.
- [Niemand hat «Meldung nicht zugewiesener Prozesse erhalten»] → Das Ergebnis der Aufgabe nennt es, und neue Prozesse bleiben zu melden.

## Migration Plan

1. Deployment mit Migration. Ohne Prozessart geschieht nichts.
2. «Prozesse bearbeiten» und «Meldung nicht zugewiesener Prozesse erhalten» zuweisen, auch den Superusern, die Zugriff brauchen.
3. Je Prozess ein eigener Change: Vorlagentexte und Beilagen erfassen, Vorschau prüfen, im Dashboard abschalten.

Rückbau durch Zurücksetzen von Code und Migration; verloren gehen nur Prozesse und Vorlagen.
