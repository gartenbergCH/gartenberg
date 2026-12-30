# Design

## Context

Motivation siehe proposal.md. Befunde aus gartenberg-dashboard, dem Code des Hostings (juntagrico-paas), der Brevo-Dokumentation und dem lokalen Produktionsdump vom 28.12.2026:

- **Hosting:** Eigene Umgebungsvariablen lassen sich je App erfassen und als geheim markieren (`AppEnvVar`). Beim Einrichten einer Staging-Instanz werden sie nicht mitkopiert, die Datenbank hingegen schon. Staging setzt `JUNTAGRICO_STAGING=1`.
- **Mengen:** 131 Hauptbezüger, 80 Nebenbezüger, 26 Genossenschafter ohne Abo, 132 Interessierte. Keine Überschneidungen, keine ungültige E-Mail-Adresse.
- **Brevo-Limite:** 10 Anfragen pro Sekunde und 36'000 pro Stunde auf `/v3/contacts/…`, danach 429 mit `x-sib-ratelimit-reset`.
- **Brevo-Kontakte:** `GET /contacts` liefert je Kontakt `listIds` und `emailBlacklisted`. `PUT /contacts/{id}` kennt `attributes`, `listIds` (aufnehmen) und `unlinkListIds` (entfernen). Wird dabei die E-Mail-Adresse geändert, hebt Brevo eine Blockierung auf.
- **Nicht dokumentiert:** ob eine Blockierung das Löschen und Neuanlegen übersteht, ob nicht gesendete Felder unverändert bleiben und ob die Reihenfolge beim Blättern stabil ist.
- **Dashboard:** `SyncDomainService` vergleicht Liste für Liste und löscht sofort. Ein Wechsel vom Hauptbezüger zum Genossenschafter ohne Abo ist deshalb Löschen und Neuanlegen. `BrevoClient` blättert, bis die Anzahl stimmt, und endet nie, wenn sie sich unterwegs ändert.
- **Protokoll:** `JobRun` hat nur `result`, eine Zeile ohne Personendaten, die auch in Liste und Fehlermail steht.

## Goals / Non-Goals

**Goals:** Abgleichsregeln, die sich ohne HTTP und ohne Mail testen lassen; ein unterbrochener Lauf heilt sich beim nächsten selbst; nachvollziehbar, wer wann warum geändert wurde.

**Non-Goals:** allgemeiner Brevo-Client, Warteschlange, strukturiertes Protokoll mit Teilschritten, Auswertungen über Läufe hinweg.

## Decisions

### Ablauf im Protokoll

**Textfeld `JobRun.log`**, geschrieben über ein Argument der Aufgabe: Der Runner ruft `job.run(log)` auf, `log('…')` hängt eine Zeile mit Uhrzeit an und speichert sie sofort. So bleibt sie bei Fehler und Abbruch erhalten. Die bestehende Aufgabe `report_open_changes` und die Anleitung im README werden angepasst. Alternativen:

- Eigenes Modell je Zeile: filterbar, aber mehr Tabellen und Oberfläche ohne erkennbaren Nutzen.
- Python-Logging mit einem Handler abfangen: nimmt auch Zeilen fremder Module mit, und die Personendaten in deren Meldungen landeten im Protokoll.
- Optionales Argument: zwei Signaturen für dasselbe. Es gibt erst eine Aufgabe, darum gleich einheitlich.

**Ids statt Personendaten.** Eine Zeile lautet etwa «GartenBerg: Mitglied 123, Brevo 456: aus Hauptbezüger entfernt». Das Mitglied findet man über die Id in der Datenverwaltung, den Kontakt über `https://app.brevo.com/contact/index/<id>`. Damit bleibt die heutige Regel, dass das Protokoll keine Namen, E-Mail-Adressen und Telefonnummern enthält, und `view_jobrun` gibt nicht mehr preis als bisher. Das Mitglied wird über die E-Mail-Adresse aller Mitglieder bestimmt, nicht nur jener mit Sollliste. Der Ablauf erscheint nur beim einzelnen Lauf, weil er für die Liste zu lang ist.

### Start von Hand

**Eigener Prozess statt im Webprozess.** Der Knopf legt den `JobRun` an und startet losgelöst `manage.py run_jobs --run <id>` im selben Container (`subprocess.Popen` mit `start_new_session`). Danach führt er zum neuen Lauf. Scheitert der Start des Prozesses, wird der Lauf als fehlgeschlagen abgeschlossen. Alternativen:

- In der Anfrage ausführen: Ein langsamer Lauf stiesse an die Zeitlimite des Webservers und würde mitten im Abgleich beendet.
- Vormerken und vom Cronjob ausführen lassen: bis zu einer Stunde Wartezeit, also nicht sofort.
- Thread im Webprozess: endet mit dem Worker.
- Celery oder Ähnliches: zusätzlicher Dienst, den das Hosting nicht anbietet.

**Knöpfe über der Liste der Aufgabenläufe** (`change_list_template`), als POST mit CSRF-Token. Berechtigung `gartenberg.run_jobs` am Modell `JobRun`, getrennt vom Ansehen, weil ein Start Kontakte löschen und Mails auslösen kann. Wer gestartet hat, steht als erste Zeile im Ablauf.

**Sperre:** ein zweiter `UniqueConstraint` auf `job`, bedingt auf Status «läuft». Die Datenbank verhindert damit gleichzeitige Läufe über alle Wege. Vor jedem Start schliesst der Runner Läufe derselben Aufgabe ab, die seit über einer Stunde auf «läuft» stehen. Bei einem automatischen Lauf wird so auch der Eintrag für den Tag nicht angelegt, er ist in der nächsten Stunde also noch fällig. Die Migration schliesst zuerst bestehende hängende Läufe ab.

**Vorschau:** `daily_job` nimmt freiwillig eine zweite Funktion `preview` entgegen; `JobRun.preview` kennzeichnet den Lauf. Auf der Kommandozeile `run_jobs brevo-sync --preview`. In der Datenverwaltung ist die Vorschau am nützlichsten, weil sie dort mit den aktuellen Produktionsdaten rechnet statt mit einem Dump. `plan()` ändert nichts, darum braucht die Ausführung dafür keinen Schalter.

### Empfänger der Fehlermails

**Berechtigung `gartenberg.receive_job_failures`** am Modell `JobRun`, für alle Aufgaben gemeinsam und mit derselben Empfängerauswahl wie die fachlichen Mails. Fehlermails sind technisch und helfen hinter der allgemeinen Kontaktadresse kaum jemandem. Ohne Zugewiesene gehen sie weiterhin dorthin, damit kein Fehler unbemerkt bleibt. Verworfen: `CONTACTS['technical']` von juntagrico, denn diese Adresse erscheint auch auf der Login-Seite und ist Absender der Mails zum Zurücksetzen des Passworts.

### Einstellungen

| Modell | Felder |
|---|---|
| `BrevoAccount` | `account` (Auswahl GartenBerg/Irene, eindeutig), `main_list`, `co_list`, `no_subscription_list`, `interested_list` (freiwillig), `interested_manual_list` (freiwillig), `delete_unlisted` (Standard aus), `active` (Standard aus) |
| `BrevoProtectedAddress` | `address` (eindeutig, klein geschrieben), `note` |

**Zwei Zeilen im selben Modell** statt zweier Sätze Einstellungen: Beide Konten durchlaufen denselben Code, die Unterschiede sind Daten. Das Dashboard bereinigt verwaiste Kontakte nur bei GartenBerg; dafür steht `delete_unlisted`. Standard aus, weil im Konto Irene Kontakte liegen könnten, die nichts mit GartenBerg zu tun haben.

**`active`** trennt Einrichten und Umstellen. Ohne diesen Schalter liefe nach dem Erfassen am nächsten Morgen der erste Abgleich, ob die Vorschau geklärt ist oder nicht.

**Geschützte Adressen als Zeilen** wie `WatchedEmailAddress`, statt eines Textfelds mit Trennzeichen: Tippfehler fallen beim Erfassen auf. Sie gelten wie bisher für beide Konten.

**Schlüssel:** `BREVO_API_KEY_GARTENBERG` und `BREVO_API_KEY_IRENE`, in `settings.py` gelesen. Die Datenverwaltung zeigt je Konto nur, ob die Variable gesetzt ist.

**Testumgebungen:** `BREVO_API_URL` überschreibt die Adresse der API. Ist sie nicht gesetzt und läuft die Anwendung mit DEBUG oder `JUNTAGRICO_STAGING`, gilt Brevo als abgeschaltet. Damit kann weder ein kopierter Schlüssel auf Staging noch ein lokaler Dump echte Kontakte löschen. Dass Staging die Variablen heute nicht kopiert, ist keine Zusicherung.

### Abgleich

Paket `gartenberg/brevo/`:

| Modul | Inhalt |
|---|---|
| `client.py` | HTTP mit `requests`: Listen und Kontakte lesen, Kontakt anlegen, ändern, löschen; Wiederholungen, `BrevoError` |
| `accounts.py` | Einrichtung je Konto prüfen: Schlüssel, Einstellungen, hinterlegte Listen; gemeinsam für Abgleich, Meldung und Seite |
| `targets.py` | Sollbestand aus den Betriebsdaten: je Mitglied Id, Name, Adresse und Rolle |
| `sync.py` | `plan()` ohne Seiteneffekte, Ausführung, Aufgabe |
| `blocked.py` | blockierte Kontakte für Seite und Meldung, Aufgabe |

**Eine Momentaufnahme je Konto.** Zuerst werden alle Listen und Kontakte gelesen, daraus entsteht der ganze Plan, erst dann wird geändert. Das Dashboard fragt für jede fehlende Person einzeln nach. Bei rund 400 Kontakten genügen eine oder zwei Seiten zu 500. Gelesen wird aufsteigend nach Erstellung, damit neue Kontakte hinten dazukommen; doppelte werden an der Id erkannt. Stimmt die Anzahl am Schluss nicht, bricht das Konto vor der ersten Änderung ab.

**Plan je Person statt je Liste.** Jedes Mitglied hat höchstens eine Rolle, in dieser Rangfolge: Hauptbezüger, Nebenbezüger, Genossenschafter ohne Abo, Interessierte. Aus aktuellen Listen und Sollliste ergibt sich je Kontakt genau eine Aktion:

| Kontakt | Sollliste | Aktion |
|---|---|---|
| fehlt | ja | anlegen mit Liste |
| vorhanden | ja | ein `PUT` mit den Unterschieden: aufnehmen, aus anderen verwalteten Listen entfernen, Name |
| vorhanden | nein, danach noch auf einer Liste | aus verwalteten Listen entfernen |
| vorhanden | nein, danach auf keiner Liste | löschen; wenn geschützt, nur entfernen |
| schon ohne Liste | nein | löschen, falls `delete_unlisted` und nicht geschützt |

Verwaltet sind die vier hinterlegten Ziellisten, nicht «Interessierte (manuell)». Ein Listenwechsel ist damit ein einziger Aufruf auf demselben Kontakt. Gelöscht wird direkt, ohne vorher aus der Liste zu entfernen: Bricht der Lauf ab, steht der Kontakt noch auf der Liste, und der nächste Lauf findet ihn auch ohne `delete_unlisted`.

**`PUT` über die Kontakt-Id**, ohne E-Mail-Adresse und ohne `emailBlacklisted`. So kann keine Blockierung aufgehoben werden, und es ist nichts zu kodieren. Die Sammelaufrufe `contacts/add` und `contacts/remove` bräuchten weniger Anfragen, melden Teilfehler aber uneinheitlich; bei wenigen Änderungen pro Tag zählt das nicht. Dass `PUT` eine Blockierung in Ruhe lässt, prüft Aufgabe 6.2 am echten Brevo.

**Sollbestände** nach den Regeln des Dashboards (`JdbcKontaktRepository`, `JdbcAboRepository`), als Django-Abfragen. Alle Bedingungen an Mitgliedschaft und Abo gehören in einen `filter()` auf `SubscriptionMembership`, wie in `tellidepot.py`. juntagricos `active()` und `joined()` zählen den letzten Tag anders und eignen sich nicht. Die eigene Bedingung des Dashboards zu Anteilscheinen der Interessierten entfällt durch die Rangfolge.

**Sicherung gegen leere Daten:** Ohne einen einzigen Hauptbezüger wird abgebrochen. Eine prozentuale Grenze wurde verworfen, sie schlüge am Jahresende bei vielen Austritten falsch an.

**Fehler:** Lesende Anfragen werden bei Netzwerkfehler und 5xx zweimal wiederholt, bei 429 wartet jede Anfrage die Zeit aus `x-sib-ratelimit-reset`, höchstens 60 Sekunden, und versucht es einmal erneut. Eine übrige 4xx-Antwort auf eine Änderung betrifft nur diesen Kontakt. Alles andere (Netzwerk, 401, 403, 5xx, erneut 429) bricht das Konto ab, damit ein Ausfall nicht hunderte Wartezeiten auslöst. Schreibende Anfragen werden nach einem Netzwerkfehler nicht wiederholt. Weiterleitungen werden nicht verfolgt, weil der Schlüssel in einem eigenen Header steckt.

`BrevoError` enthält Methode, Pfad mit Ids, Statuscode und Brevos `code`, nie dessen `message`: Sie kann die E-Mail-Adresse enthalten. Am Schluss wirft die Aufgabe eine einzige Ausnahme mit den Anzahlen und Fehlern beider Konten, was genau eine Fehlermail ergibt. Der Bericht über das Ausgeführte geht vorher hinaus.

**Zwei Aufgaben, beide mit Startstunde 6:** zuerst `brevo-sync`, dann `brevo-blocked`, in dieser Reihenfolge registriert. Der Runner führt sie nacheinander und unabhängig aus, die Meldung sieht so den abgeglichenen Stand.

**Nachweis «gleiches Resultat wie bisher»** in zwei Schritten, weil sie Verschiedenes belegen:

1. *Sollbestände:* Die SQL-Abfragen des Dashboards und `targets.py` laufen auf demselben Produktionsdump und müssen dieselben Personen je Liste ergeben. Das prüft die Regeln, unabhängig von Brevo und vom Zeitpunkt.
2. *Gesamtergebnis:* In der Produktion zuerst den Abgleich im Dashboard von Hand starten, gleich danach die Vorschau. Erwartet sind null Änderungen. Das Dashboard arbeitet mit der nächtlichen Kopie, darum sind heute erfasste Änderungen der einzige zulässige Unterschied, nebst den im Proposal genannten Abweichungen.

### Seite, Berechtigung und Mails

**Berechtigung** `gartenberg.view_contact_sync` an `BrevoAccount`. Die Einstellungen ändert, wer die üblichen Rechte auf die beiden Modelle hat. Eine Berechtigung für Seite und Mails wie beim Tellidepot; getrennte ergäben bei denselben Personen nur mehr Verwaltung.

**Empfänger:** Die Abfrage aus `tellidepot.py` wird nach `gartenberg/jobs/recipients.py` verschoben und von allen drei Aufgaben benutzt.

**Mails** als Text über `EmailBuilder`, wie beim Tellidepot. Der Bericht gliedert nach Konto, darin nach aufgenommen, geändert, entfernt und gelöscht. Der Link bei blockierten Kontakten ist `https://app.brevo.com/contact/index/<id>`.

**Seite** unter `manage/contact-sync` auf Basis von `juntagrico/manage/base.html`, Menüeintrag über `register_admin_menu`. Sie liest live wie im Dashboard, mit 10 Sekunden Zeitlimite und ohne Wiederholung, damit sie keinen Webprozess lange belegt. Die Aufgaben warten bis zu 30 Sekunden, weil Brevo vereinzelt langsam antwortet.

## Risks / Trade-offs

- [Abgleich löscht wegen eines Fehlers zu viel] → Vorschau vor der Aktivierung, vollständiges Lesen vor der ersten Änderung, Abbruch ohne Hauptbezüger, Ablauf und Bericht mit jeder Löschung. Ein gelöschter Kontakt lässt sich neu anlegen, sein Verlauf bei Brevo nicht.
- [Gelöschter Kontakt ohne Mitglied ist im Protokoll nur mit der Brevo-Id genannt, die es danach nicht mehr gibt] → Name und E-Mail-Adresse stehen im Änderungsbericht per Mail. Deshalb muss die Berechtigung vor dem Aktivieren jemandem zugewiesen sein.
- [Mitglied ändert seine E-Mail-Adresse] → alter Kontakt gelöscht, neuer angelegt, wie bisher. Eine Blockierung der alten Adresse gilt für die neue nicht.
- [Brevo blockiert unbekannte IP-Adressen] → beim Konto Irene eingeschaltet, das Konto GartenBerg nahm Anfragen von einer beliebigen Adresse an. Ein Abweisen meldet die Fehlermail mit `401 unauthorized`, gleich wie ein falscher Schlüssel. Zieht das Hosting um, ändert sich die Adresse.
- [Dashboard und juntagrico gleichen beide ab] → gleiche Sollbestände, darum verträglich, aber das Dashboard löscht weiterhin beim Listenwechsel. Es soll noch am selben Tag abgeschaltet werden.
- [Bericht lässt sich nicht versenden] → Lauf gilt als fehlgeschlagen, die Änderungen stehen mit Ids im Ablauf.
- [Deployment beendet einen von Hand gestarteten Lauf] → Lauf steht auf «läuft», ein neuer ist nach spätestens einer Stunde möglich; der Abgleich holt den Rest nach.
- [Cronjob «Mitglieder an Einsätze erinnern» ausgeschaltet] → wie bei allen Aufgaben Stillstand ohne Fehlermail; im Protokoll sichtbar.

## Migration Plan

Zuerst wird nur das Konto GartenBerg umgestellt. Irene folgt, sobald die IP-Freigabe geklärt ist (Schritt 7); bis dahin gleicht das Dashboard dieses Konto weiterhin ab.

1. Bei Brevo im Konto GartenBerg prüfen, dass unbekannte IP-Adressen nicht blockiert werden.
2. Deployment mit Migrationen. Ohne Schlüssel und Einstellungen geschieht nichts.
3. Konto GartenBerg (inaktiv, mit `delete_unlisted`) und geschützte Adressen aus dem Dashboard übernehmen, danach `BREVO_API_KEY_GARTENBERG` setzen und die App neu starten. Für Irene weder Konto noch Schlüssel erfassen: Ein Schlüssel ohne Konto lässt jeden Lauf fehlschlagen, ein Konto ohne Freigabe jede Vorschau. Patrick «Aufgabenläufe ansehen», «Aufgaben starten», «Fehlermeldungen der Aufgaben erhalten» und «Kontaktsync ansehen und Meldungen erhalten» zuweisen, die letzte auch weiteren zuständigen Personen.
4. Im Dashboard «Brevo: Synchronisation» von Hand starten, gleich danach hier die Vorschau. Jede Änderung klären und wiederholen, bis nur noch begründete bleiben.
5. Im Dashboard den Teilschritt «Brevo: Blockierte Kontakte melden» und aus «Brevo: Synchronisation» alle Teilschritte ausser «Verteilerlisten aktualisieren (Irene)» entfernen. Einzeln abschalten lassen sie sich dort nicht, es braucht eine Codeänderung; den ganzen Job abzuschalten hielte auch Irene an. Danach hier das Konto GartenBerg aktivieren und den Abgleich einmal von Hand starten. Erwartet ist ein Lauf ohne Änderungen.
6. Am nächsten Morgen Protokoll, Ablauf und Mails prüfen.
7. Irene: beim Betreiber des Hostings (`host1.juntagrico.org`) die ausgehende IP-Adresse erfragen und ob sie fest ist, sie im Konto Irene freigeben. Danach Konto (inaktiv, ohne `delete_unlisted`) und Schlüssel erfassen, Schritt 4 für Irene wiederholen, die Synchronisation im Dashboard ganz abschalten und das Konto aktivieren.

Rückbau: Konten auf inaktiv setzen und die Aufgaben im Dashboard wieder einschalten.
