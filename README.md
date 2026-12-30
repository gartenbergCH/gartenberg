# Juntagrico for Gartenberg

This repository sets up a project to be used with juntagrico.science as hosting.

## Vorgenommene Anpassungen/Konfigurationen

* Assignment Request und Billing Plugin installiert, Postgres Plugin (SQL-Konsole) installiert aber deaktiviert
* Name, Adresse, Bankverbindungsdaten
* Preis pro Anteilschein
* Link zu Betriebsreglement und Statuten
* Logo
* Mitglieder sehen ihre eigenen Rechnungen im Benutzermenü (BILLS_USERMENU)

Angepasste Seiten
* signup.html -> Hinweis auf Probekorb
* createsubscription -> select_start_date.html -> Hinweis auf sofort möglichen Start
* menu/admin/assignments.html -> Menüpunkte «Nachholen», «Jahresvergleich» und «Verfrüht» (siehe unten)
* menu/admin/key_figures.html -> Menüpunkt «Kennzahlen» (siehe unten)
* menu/admin/depots.html -> Menüpunkt «Tellidepot» (siehe unten)
* menu/admin/contact_sync.html -> Menüpunkt «Kontaktsync» (siehe unten)
* manage/subscription/show.html -> Button «Export als CSV» (siehe unten)
* manage/share/show.html, manage/share/canceled.html -> Spalte «Ausgeliehen» (siehe unten)
* manage/share/show.html -> Spalte «Mitgliedschaftsjahre» (siehe unten)
* Admin Anteilschein -> Checkbox «Ausgeliehen» (siehe unten)
* Admin Rechnung -> Betrag schreibgeschützt (Summe der Positionen), Änderungen nur über die Positionen

### Nachholeinsätze

Leistet ein Abo in einem Jahr zu wenige Arbeitseinsätze, holt es sie im Folgejahr nach. Dafür erhält es je Einsatz einen
Bestandteil aus dem Paket «Einsatz nachholen» (Name in `CATCH_UP_BUNDLE_NAME`, `settings.py`). Das Paket braucht genau
einen Abo-Typ mit 1 benötigten Arbeitseinsatz.

«Arbeitseinsätze» > «Nachholen» (`/manage/assignments/catch-up`) zeigt pro Jahr alle betroffenen Abos:

* **Grün:** alle benötigten Einsätze sind geleistet (reguläre und nachzuholende).
* **Gelb:** mindestens so viele Einsätze geleistet, wie nachzuholen sind, aber noch nicht alle benötigten.
* **Rot:** noch nicht so viele Einsätze geleistet, wie nachzuholen sind.

Als geleistet zählen Einsätze bis und mit heute, spätere stehen als «angemeldet» daneben. Ein Nachholeinsatz gehört zum
Jahr seines Deaktivierungsdatums; ohne dieses Datum zählt er ab der Aktivierung jedes Jahr.

Eintragen lassen sich Nachholeinsätze auf derselben Seite für das aktuelle und das nächste Jahr (Recht «Abo Bestandteil
hinzufügen»). Ändern und Löschen geht in der Datenverwaltung beim Abo. Umgesetzt in `gartenberg/catch_up.py`.

### Jahresvergleich der Arbeitseinsätze

«Arbeitseinsätze» > «Jahresvergleich» (`/manage/assignments/year-comparison`) stellt zwei der letzten sechs Jahre je Monat
gegenüber, ohne Auswahl das Vorjahr und das laufende Jahr. Sichtbar für alle, die Arbeitseinsätze ansehen oder ändern dürfen.

* **Ausgeschrieben:** Summe der erfassten Plätze.
* **Belegt:** Summe der Werte aller Zuweisungen, nicht die Anzahl Personen.

Abgesagte Einsätze zählen nicht, bevorstehende zählen mit. In Klammern steht das laufende Total seit Jahresbeginn. Umgesetzt
in `gartenberg/year_comparison.py`.

### Verfrühte Arbeitseinsätze

Leistet ein Mitglied einen Einsatz, bevor es einem Abo beitritt, rechnet juntagrico ihn keinem Abo an. Das gilt auch in einer
Lücke zwischen zwei Abos. «Arbeitseinsätze» > «Verfrüht» (`/manage/assignments/early`) zeigt alle solchen Einsätze, ohne
künftige und abgesagte und ohne jene von Personen, die danach keinem Abo beigetreten sind.

* **Nachtragen:** den Einsatz in der Datenverwaltung innerhalb der Laufzeit des Abos nachtragen und danach auf der Seite mit
  «Nachtrag bestätigen» vermerken. Der Vermerk lässt sich nicht zurücknehmen. Wird stattdessen der Einsatz selbst verschoben
  oder das Beitrittsdatum korrigiert, verschwindet er von allein aus der Liste.
* **Tägliche Mail:** Offene Einsätze gehen ab 6 Uhr an alle aktiven Mitglieder, denen «Meldung verfrühter Arbeitseinsätze
  erhalten» (`gartenberg.receive_early_assignments`) am Benutzer oder über eine Gruppe zugewiesen ist. Superuser erhalten sie
  nur mit Zuweisung. Ist nichts offen, gibt es keine Mail. Auslöser und Protokoll siehe «Wiederkehrende Aufgaben»
  (`early-assignments`).
* **Rechte für die Seite:** Sie öffnet, wer Arbeitseinsätze ansehen oder ändern darf; bestätigen kann, wer sie ändern darf. Die
  Berechtigung für die Mail allein genügt nicht, um deren Links zu öffnen.
* **Rechte zum Nachtragen:** Vergangene Einsätze lassen sich in der Datenverwaltung nur mit der juntagrico-Berechtigung «kann
  vergangene Jobs editieren» (`juntagrico.can_edit_past_jobs`) erfassen oder verschieben.

Umgesetzt in `gartenberg/early_assignments.py`.

### Kennzahlen

«Kennzahlen» im Adminmenü zeigt «Jahreskennzahlen», «Aboverlauf» und «Anteilscheinverlauf» (`/manage/key-figures/…`).
Nötig ist die Berechtigung «Kennzahlen ansehen» (`gartenberg.view_key_figures`), zuweisbar in der Datenverwaltung.

Alle Werte werden bei jedem Aufruf aus den aktuellen Daten berechnet, gespeichert wird nichts. Korrekturen an alten Daten
ändern deshalb auch vergangene Jahre. Umgesetzt in `gartenberg/key_figures/`, die Zählregeln stehen in den
Spezifikationen `key-figures-yearly` und `key-figures-history` unter `openspec/`.

* **Preisänderung:** Juntagrico kennt nur den aktuellen Preis eines Abo-Typs. Bei jeder Änderung den bisherigen Preis in
  `FORMER_SUBSCRIPTION_PRICES` (`settings.py`) ergänzen, mit dem letzten Jahr, in dem er galt. Sonst ändert sich der
  Aboumsatz vergangener Jahre.
* **Umbenennung:** Korbgrössen und Kategorien werden am Namen erkannt (`BASKET_SIZES`, `VEGETABLE_CATEGORY_NAME`,
  `FARM_PRODUCT_CATEGORY_NAME`). Fehlt einer in der Datenverwaltung, weisen die Jahreskennzahlen darauf hin.
* **Chart.js:** Die Datei liegt im Repo, die Version steht in `package.json` und wird von Dependabot gepflegt.
  `.github/workflows/dependabot-assets.yml` zieht die Datei im selben PR nach. Von Hand: `tooling/docker.sh assets`.

### Wiederkehrende Aufgaben

Tägliche Aufgaben laufen von selbst. Ausgelöst werden sie vom stündlichen Cronjob «Mitglieder an Einsätze erinnern» des
Hostings (`remind_members`, Minute 17), den GartenBerg erweitert. **Wird dieser Cronjob ausgeschaltet, steht alles still,
ohne Fehlermail.** Ob die Aufgaben laufen, zeigt das Protokoll.

* **Fälligkeit:** beim ersten Auslösen ab der Startstunde (Schweizer Zeit), höchstens einmal pro Tag, auch nach einem Fehler
  oder Abbruch. Verpasste Vortage werden nicht nachgeholt.
* **Protokoll:** «Aufgabenläufe» in der Datenverwaltung (Berechtigung `gartenberg.view_jobrun`), nur lesbar, 90 Tage lang.
  Der einzelne Lauf zeigt zusätzlich den Ablauf, Zeile um Zeile mit Uhrzeit. Personen stehen dort mit der Id des Mitglieds,
  nie mit Name, E-Mail-Adresse oder Telefonnummer.
* **Nie gleichzeitig:** Dieselbe Aufgabe läuft nie zweimal zugleich. Bleibt ein Lauf auf «läuft» stehen, wurde er
  abgebrochen, etwa durch ein Deployment. Nach einer Stunde gilt er beim nächsten Start als fehlgeschlagen.
* **Fehler:** Mail mit Grund und Link auf den Protokolleintrag an alle Mitglieder mit der Berechtigung «Fehlermeldungen der
  Aufgaben erhalten» (`gartenberg.receive_job_failures`), am Benutzer oder über eine Gruppe. Ist sie niemandem zugewiesen,
  geht die Mail an `CONTACTS['general']`. Der Link braucht `gartenberg.view_jobrun`. Der Stacktrace steht im Log.
* **Von Hand:** «Jetzt ausführen» über der Liste der Aufgabenläufe (zusätzlich nötig: Berechtigung «Aufgaben starten»,
  `gartenberg.run_jobs`) oder `./manage.py run_jobs <name>` startet eine Aufgabe sofort, zusätzlich zum automatischen Lauf.
  Der Knopf startet einen eigenen Prozess und führt gleich zum neuen Lauf; Ergebnis und Ablauf erscheinen beim Neuladen.
  Ohne Name führt das Kommando die fälligen Aufgaben aus.
* **Vorschau:** Bietet eine Aufgabe sie an, zeigt der Knopf «Vorschau» oder `./manage.py run_jobs <name> --preview` im
  Ablauf, was ein Lauf ändern würde, ohne etwas zu ändern.

Neue Aufgabe: eine Funktion in `gartenberg/scheduled.py` registrieren (wird beim Start geladen). Die Fachlogik gehört ins
Modul ihres Themas. Mit `log` hält sie Zeilen im Ablauf fest, jede wird sofort gespeichert. Der Rückgabewert ist das Ergebnis.
Fehler sind Ausnahmen; ihre Meldung steht in Protokoll und Mail. Keiner dieser Texte darf Namen, E-Mail-Adressen oder
Telefonnummern enthalten, Personen werden mit einer Id genannt. Eine Vorschau ist eine zweite Funktion mit derselben
Signatur: `daily_job(…, preview=funktion)`.

```python
from gartenberg.jobs.registry import daily_job


@daily_job('beispiel', 'Beispielaufgabe', hour=6)
def beispiel(log):
    log('Mail an Mitglied 12, 34, 56')
    return '3 Mails versendet'
```

Umgesetzt in `gartenberg/jobs/`.

### Tellidepot

«Depots» > «Tellidepot» (`/manage/depot/telli`) gleicht den WhatsApp-Chat des Depots Aarau Telli mit dessen Mitgliedern ab.
Gespeichert wird nur, was im Chat steht; der Status ergibt sich bei jedem Aufruf aus den aktuellen Betriebsdaten:

* **Einzutragen:** gehört zum Depot, das Eintragen ist noch nicht bestätigt.
* **Eingetragen:** im Chat mit der aktuellen Nummer. Es gilt die Mobilnummer, ohne brauchbare Mobilnummer die Telefonnummer.
* **Nummer geändert:** im Chat steht noch die bisherige Nummer.
* **Kein WhatsApp:** so markiert, wird nicht gemeldet.
* **Auszutragen:** im Chat, gehört aber nicht mehr zum Depot. Wer nur pausiert (die nächste Abo-Mitgliedschaft im Depot hat
  bereits ein Beitrittsdatum), behält den Status, mit dem Ende der Pause.

Jede Änderung im Chat wird danach auf der Seite bestätigt. Hat sich Status oder Nummer inzwischen geändert, wird die
Bestätigung mit einem Hinweis abgewiesen.

* **Berechtigung:** «Tellidepot verwalten» (`gartenberg.manage_tellidepot`), zuweisbar in der Datenverwaltung am Benutzer oder
  über eine Gruppe. Sie zeigt Name, E-Mail-Adresse und Telefonnummern der Mitglieder dieses Depots, auch ohne weitere Rechte.
* **Tägliche Mail:** Offene Mutationen gehen ab 6 Uhr an alle aktiven Mitglieder, denen die Berechtigung zugewiesen ist.
  Superuser sehen die Seite immer, erhalten die Mail aber nur mit Zuweisung. Ist nichts offen, gibt es keine Mail. Auslöser und
  Protokoll siehe «Wiederkehrende Aufgaben» (`tellidepot-chat`).
* **Umbenennung:** Das Depot wird am Namen erkannt (`TELLIDEPOT_NAME`, `settings.py`). Fehlt es, zeigt die Seite einen Hinweis,
  und die tägliche Aufgabe schlägt mit einer Fehlermail fehl. Die Bestätigungen bleiben erhalten.

Umgesetzt in `gartenberg/tellidepot.py`.

### Kontaktsync

Die Verteilerlisten der Brevo-Konten GartenBerg und Irene werden täglich ab 6 Uhr mit den Betriebsdaten abgeglichen (Aufgabe
`brevo-sync`, siehe «Wiederkehrende Aufgaben»). Jede Person gehört je Konto auf höchstens eine Liste, es gilt die erste
zutreffende. Erster und letzter Tag zählen dazu:

* **Hauptbezüger:** Hauptbezüger eines nicht deaktivierten Abos, auch eines bestellten, noch nicht aktivierten.
* **Nebenbezüger:** laufende Mitgliedschaft in einem laufenden Abo.
* **Genossenschafter ohne Abo:** mindestens ein bezahlter, nicht zurückbezahlter Anteilschein.
* **Interessierte:** war Mitglied eines inzwischen deaktivierten Abos. Nur, wenn für das Konto eine solche Liste hinterlegt ist.

Zugeordnet wird über die E-Mail-Adresse. Fehlende Kontakte werden angelegt, Namen nachgeführt. Wer die Liste wechselt, behält
seinen Kontakt samt Blockierung. «Interessierte (manuell)» und nicht hinterlegte Listen bleiben unverändert, ebenso Kontakte
ohne E-Mail-Adresse. Geändert wird erst, wenn alle Listen und Kontakte gelesen sind; fehlt eine Liste oder gibt es keinen
einzigen Hauptbezüger, bleibt das Konto unverändert, und die Aufgabe schlägt fehl.

* **Löschen:** Wer durch den Abgleich seine letzte Liste verliert, wird bei Brevo gelöscht. Mit «Alle Kontakte ohne Liste
  löschen» (am Konto) gilt das auch für Kontakte, die schon vorher auf keiner Liste standen. Ausgenommen sind die «Geschützten
  Adressen (Brevo)» in der Datenverwaltung, etwa Testempfänger einer Kampagne. Sie gelten für beide Konten.
* **Einstellungen:** «Brevo-Konten» in der Datenverwaltung enthält je Konto die Nummern der Listen. Ein neues Konto ist inaktiv und
  wird erst nach dem Aktivieren abgeglichen. Die API-Schlüssel stehen in den Umgebungsvariablen `BREVO_API_KEY_GARTENBERG` und
  `BREVO_API_KEY_IRENE`; die Datenverwaltung zeigt nur, ob sie gesetzt sind. Fehlt zu einem aktiven Konto der Schlüssel oder
  zu einem Schlüssel das Konto, schlägt die Aufgabe fehl.
* **IP-Freigabe:** Brevo kann ein Konto auf freigegebene IP-Adressen beschränken, beim Konto Irene ist das eingeschaltet. Eine nicht
  freigegebene Adresse und ein falscher Schlüssel sehen im Protokoll gleich aus (`401 unauthorized`), also beides prüfen. Freigeben
  lässt sich die ausgehende Adresse des Hostings bei Brevo unter «Security» → «Authorised IPs»
  (https://app.brevo.com/security/authorised_ips).
* **Vorschau:** Sie zeigt bei den Aufgabenläufen für alle erfassten Konten, auch inaktive, was ein Lauf ändern würde. Vor dem
  Aktivieren und nach jeder Änderung der Einstellungen ausführen.
* **Seite «Kontaktsync»** im Adminmenü (`/manage/contact-sync`): blockierte Kontakte des Kontos GartenBerg, die auf mindestens
  einer Liste stehen, bei jedem Aufruf frisch von Brevo gelesen. Blockierte Kontakte erhalten keine Rundmails mehr.
* **Meldung blockierter Kontakte:** täglich nach dem Abgleich (Aufgabe `brevo-blocked`), solange die Blockierung besteht und das
  Konto GartenBerg aktiv ist. Nicht gemeldet wird, wer nur auf den Listen Nebenbezüger, Interessierte und «Interessierte (manuell)»
  steht.
* **Berechtigung:** «Kontaktsync ansehen und Meldungen erhalten» (`gartenberg.view_contact_sync`) öffnet die Seite und bestimmt,
  wer die Meldung und den Bericht über ausgeführte Änderungen per Mail erhält. Beide enthalten Namen und E-Mail-Adressen, das
  Protokoll nur Ids. Superuser sehen die Seite immer, erhalten die Mails aber nur mit Zuweisung.
* **Staging und Debug-Modus:** Brevo ist abgeschaltet, auch wenn Schlüssel und Konten vorhanden sind. Nur eine ausdrücklich
  gesetzte `BREVO_API_URL` schaltet es ein.

Umgesetzt in `gartenberg/brevo/`.

### Ausgeliehene Anteilscheine

Hält ein Mitglied einen Anteilschein nur leihweise, wird das im Admin am Anteilschein mit der Checkbox «Ausgeliehen»
erfasst (Recht «Anteilschein ändern»). Die Listen «Aktive Anteilscheine» (`/manage/share`) und «Gekündigte
Anteilscheine» (`/manage/share/canceled`) zeigen die filter- und sortierbare Spalte «Ausgeliehen» (`ja`/`nein`), die
API liefert `borrowed`. Das Flag ist reine Information: Kündigung, Rückzahlung und Zahlungsdatei berücksichtigen es
nicht. Nie erfasst bedeutet nicht ausgeliehen.

### Mitgliedschaftsjahre

Die Liste «Aktive Anteilscheine» (`/manage/share`) zeigt nach «Kontakt», wie viele Jahre die Person bis heute Mitglied
ist, gerundet auf eine Nachkommastelle (z. B. `4.8`). Gezählt wird ab dem Aktivierungsdatum der aktiven Mitgliedschaft,
auch wenn sie schon gekündigt ist; frühere, beendete Mitgliedschaften zählen nicht. Ohne aktive Mitgliedschaft bleibt
die Zelle leer. Stimmt ein Wert nicht, wird das Datum im Admin an der Mitgliedschaft korrigiert.

### Beobachtete E-Mail-Adressen

Um nachzuvollziehen, ob eine Person Mails erhält, können im Admin unter «Beobachtete E-Mail-Adressen» eine
oder mehrere Adressen erfasst werden. Für jedes versendete Mail (auch Systemmails), das an eine dieser Adressen
geht (To, Cc oder Bcc), entsteht ein Eintrag unter «Mails an beobachtete Adressen»: Zeitpunkt, Adresse, Rolle,
Absender, Betreff und Status (gesendet/Fehler). Mailtext, Anhänge und andere Empfänger werden nicht gespeichert.
Einträge verfallen nach 90 Tagen (personenbezogene Daten). Auf Staging (Dummy-Backend) und für im Debug-Modus
durch die Whitelist gefilterte Adressen entsteht kein Eintrag. Umgesetzt in `gartenberg/mail_backend.py`.

### Export der aktiven Abos (CSV)

Auf `/manage/subscription` lädt der Button «Export als CSV» die Datei `abos-YYYY-MM-DD.csv` herunter
(Semikolon, UTF-8 mit BOM, öffnet direkt in Excel). Spalten: `AboId`, `Deptname` (Depotname),
`Aktivierungsdatum`, `Vorname`, `Nachname`, `Inhalt` (Bestandteile, mit «; » verbunden).

* **Eine Zeile pro Abo, nur Hauptbezüger:** Vor- und Nachname sind die des Hauptbezügers; weitere
  Mitglieder des Abos fehlen im Export. Ein Abo ohne Hauptbezüger erscheint mit leeren Namensfeldern.
* Exportiert werden immer alle aktiven Abos, unabhängig vom Filter der Tabelle im Browser.
* Berechtigung wie die Seite selbst (Recht «Abo ansehen/ändern/filtern»).

### Schreibgeschützte API

JSON-API unter `/api/` mit festem Bearer-Token. Die OpenAPI-Spezifikation ist öffentlich unter
`/api/openapi.json` abrufbar (keine interaktive Docs-Seite).

* `GET /api/shares/{id}`: `value` (Wert in CHF als String, z.B. `"250.00"`), `paid_date`, `cancelled_date`, `termination_date`, `payback_date`, `notes`,
  `borrowed` (Boolean, nie `null`: `true`, wenn der Anteilschein als ausgeliehen erfasst ist, sonst `false`),
  `member` (`id`, `first_name`, `last_name`, `email`, `addr_street`, `addr_zipcode`, `addr_location`, `iban`, `login_active`; Adresse und
  `iban` unverändert wie in juntagrico erfasst, `""` wenn nicht erfasst; keine Bemerkungen). IBAN und Adresse sind
  Personendaten; die IBAN erscheint nur an Anteilscheinen (auch in `GET /api/shares`), nicht in Rechnungen, Abos oder
  `work-history`; Zugang nur mit Token. `login_active` (Boolean, nie `null`, nur an Anteilscheinen und in `GET /api/members/{id}`) ist `false`,
  wenn das Benutzerkonto deaktiviert oder das Deaktivierungsdatum des Mitglieds erreicht ist; beides sperrt das Login.
* `GET /api/subscriptions/{id}`: `activation_date`, `cancellation_date`, `deactivation_date`, `end_date`,
  `creation_date`, `start_date`, `depot` {`id`, `name`}, `notes`, `primary_member` (wie `member`, zusätzlich
  `addr_street`, `addr_zipcode`, `addr_location`, `notes`), `parts` (Bestandteile mit `id`, `type` {`id`, `name`,
  `category`, `bundle_name` (Name des Abo-Pakets, leer ohne Paket), `required_assignments`, `trial_days`} und den drei Daten), `memberships` (nur erfasste Mitgliedschaften mit `join_date`/`leave_date`, nichts ergänzt), `bills` (alle Rechnungen des Hauptbezügers; Bezug zum Abo über `subscription_ids`)
* `GET /api/depot-changes/{id}`: Depotänderung eines Abos mit `subscription_id`, `status` (`pending` = gemeldet, `applied` = angewendet,
  `withdrawn` = zurückgezogen oder ersetzt), `old_depot`/`new_depot` {`id` (`null`, wenn gelöscht), `name`}, `requested_at`,
  `applied_at`, `withdrawn_at` (Zeitpunkte in ISO 8601 oder `null`). Sofort wirksame Änderungen (direkt im Admin oder bei noch
  nicht aktivem Abo) sind gleich `applied`, mit `requested_at: null`.
  juntagrico speichert keine Historie, darum zeichnet GartenBerg selbst auf (`gartenberg/depot_changes.py`), und zwar **erst ab
  der Einführung**; frühere Änderungen fehlen. Direkt per SQL geänderte Depots werden nicht erfasst.
* `GET /api/bills/{id}`: `date`, `paid`, `published` (für das Mitglied veröffentlicht; nicht der Versand der Benachrichtigung), `notification_sent` (Benachrichtigung als versandt markiert, ohne Zeitstempel), `subscription_ids` (Abos, deren Bestandteile auf der Rechnung stehen), `amount`, `open_amount` (Betrag minus
  Zahlungen), `member_id`, `member`
* `GET /api/members/{id}`: `id`, `first_name`, `last_name`, `email` und `login_active` (Bedeutung wie am Anteilschein) jedes
  Mitglieds, auch deaktivierter und solcher ohne Anteilschein oder Abo. `404` heisst, dass es das Mitglied nicht (mehr)
  gibt; beim Löschen eines Mitglieds löscht juntagrico auch sein Benutzerkonto.
* `GET /api/members/{id}/work-history`: alle Abos des Mitglieds (auch beendete) mit Mitgliedschaften
  (`join_date`/`leave_date`) und Bestandteilen sowie `assignment_years`: Arbeitseinsätze pro Jahr (`count`,
  `amount` als String, Aufteilung je Abo), auch Jahre mit 0. Gezählt wie in juntagrico: Einsätze der Abo-Mitglieder
  (auch Mitbezüger) im Zeitfenster `join_date`–`leave_date` (inklusive, Ortszeit); die Jahressumme zählt jeden
  Einsatz einmal. Ohne Absenzen und Zuschläge. Die Zählregel steht ausführlich in der OpenAPI-Beschreibung.
  Auch künftige und nicht aktivierte Abos/Bestandteile sind enthalten (keine Datumsfilterung).
* **Zeitraum eines Bestandteils:** Bestandteile haben nur `activation_date`/`deactivation_date` (können in der
  Zukunft liegen), kein `start_date`/`end_date`. Beginn = `activation_date`, sonst `start_date` des Abos (Wunschdatum);
  Ende = `deactivation_date`, sonst `deactivation_date` des Abos, sonst `end_date` des Abos (nur bei Kündigung gesetzt),
  sonst offen (unbegrenzt, nicht automatisch 31.12.). Stabiler Schlüssel des Typs ist `type.id`, der Name ist editierbar.
* **Listen** mit denselben Feldern pro Eintrag, Antwort `{"items": [...], "count": <Gesamtzahl>}`:
  * `GET /api/subscriptions?cancelled_since=YYYY-MM-DD` / `?created_since=YYYY-MM-DD` /
    `?not_deactivated_before=YYYY-MM-DD` (Deaktivierung leer oder ab Datum) / `?part_type_name_contains=probe` /
    `?part_bundle_name_contains=nachhol` (Paketname, z. B. «Einsatz nachholen») /
    `?open_part_change=true` (offene Änderung der Bestandteile: Abo ohne Kündigung mit mindestens einem
    wegfallenden Bestandteil, d. h. gekündigt und nicht deaktiviert, und mindestens einem neuen Bestandteil
    ohne Aktivierung, Kündigung und Deaktivierung; berücksichtigt alle Kategorien und Typen, `false` ergibt `422`) /
    `?not_activated=true` (`activation_date`, `cancellation_date` und `deactivation_date` leer, ohne Altersgrenze; `false` ergibt `422`) /
    `?member_id=…` (Hauptbezüger oder Mitglied des Abos, auch beendete und noch nicht aktivierte)
  * `GET /api/shares?cancelled_since=YYYY-MM-DD` / `?not_paid_back_before=YYYY-MM-DD` (Rückzahlung leer oder ab Datum) / `?member_id=…` (Anteilscheine dieses Mitglieds, auch gekündigte und zurückbezahlte)
  * `GET /api/depot-changes?changed_since=YYYY-MM-DD` (ab diesem Tag gemeldet, angewendet oder zurückgezogen) /
    `?status=pending` / `?subscription_id=…`. Um Prozesse zu starten, regelmässig mit `changed_since` und etwas Überlappung
    abfragen und Bekanntes an `id` und `status` erkennen; nur `status=pending` verpasst sofort wirksame Änderungen.
  * `GET /api/bills?paid=false` / `?member_id=…` / `?since=YYYY-MM-DD` / `?until=YYYY-MM-DD` / `?published=true`
  * Batch: `?ids=1,2,3` (höchstens 100, unbekannte Ids fehlen im Ergebnis); mit Filtern kombinierbar (UND)
  * Ohne Filter und ohne `ids` antwortet die API mit `422`. Paginierung mit `limit` (Standard 100,
    höchstens 500) und `offset`; die Liste ist vollständig, wenn `offset + len(items) >= count`.
* Nicht gesetzte Daten sind `null`, eine unbekannte Id ergibt `404`, fehlendes/falsches Token `401`.
* **Personenbezogene Daten:** Namen (auch von Mitbezügern in `work-history`), E-Mail-Adressen, Adressen und Notizen sind über das Token abrufbar,
  Name und E-Mail-Adresse von jedem Mitglied (`GET /api/members/{id}`). Das Token
  daher wie ein Passwort behandeln.
* **Token:** wird beim ersten `migrate` (Containerstart) automatisch angelegt und bleibt danach
  unverändert. Einsehbar für Superuser im Admin unter «Api tokens». Rotation: den Datensatz dort
  löschen und `./manage.py migrate` ausführen (legt ein neues Token an).
* **Protokoll:** Jeder Aufruf wird mit Zeit, Methode, Pfad, Status und Client-IP (ohne Token)
  protokolliert, einsehbar für Superuser im Admin unter «API-Zugriffe». Einträge älter als
  90 Tage werden beim nächsten Aufruf gelöscht.
* Antworten tragen `Cache-Control: no-store`. Die API nur über `https://` aufrufen.

```
curl -H "Authorization: Bearer <token>" https://<host>/api/bills/1
curl -H "Authorization: Bearer <token>" "https://<host>/api/bills?paid=false&limit=50"
# Mahnkandidaten: offen, zugestellt, mindestens 30 Tage alt
curl -H "Authorization: Bearer <token>" "https://<host>/api/bills?paid=false&published=true&until=2026-11-15"
```

### Brute-Force-Schutz (django-axes)

Nach 5 fehlgeschlagenen Logins wird die IP-Adresse für 30 Minuten gesperrt. Das gilt für das Mitglieder-Login
und das Admin-Login. Ein erfolgreiches Login setzt den Zähler zurück. Gespeichert werden nur Fehlversuche, keine
erfolgreichen Logins.

Die Client-IP stammt aus dem letzten Eintrag von `X-Forwarded-For` (siehe `gartenberg/auth.py`). Das setzt voraus,
dass genau ein Proxy (nginx) vor der Applikation steht und diesen Eintrag selbst setzt. Kommen weitere Proxies
dazu, muss die Funktion angepasst werden, sonst teilen sich alle Benutzer eine IP und sperren sich gegenseitig.

Sperre aufheben: Im Admin unter «Axes» → «Access attempts» den Eintrag löschen, oder
`manage.py axes_reset_ip <ip>` bzw. `manage.py axes_reset` (alle).

### SQL-Konsole (juntagrico-pg) bei Bedarf aktivieren

Die SQL-Konsole führt beliebiges SQL mit dem Datenbank-Benutzer der Applikation aus. Wer sie benutzen darf,
kann alle Daten lesen und ändern, Sessions anderer Benutzer übernehmen und sich selbst zum Superuser machen.
Sie ist deshalb standardmässig deaktiviert und wird nur kurz eingeschaltet, z. B. um Daten bei einer
Migration zu prüfen oder zu korrigieren.

Aktivieren (das Paket `juntagrico-pg` ist bereits in `requirements.txt`):

1. In `gartenberg/settings.py` die Zeile `'juntagrico_pg',` in `INSTALLED_APPS` und den Logger
   `'juntagrico_pg'` in `LOGGING` einkommentieren. Der Logger protokolliert jedes Statement mit Benutzer.
2. In `gartenberg/urls.py` die Zeile `path('', include('juntagrico_pg.urls')),` einkommentieren.
3. Deployen. Die Konsole ist dann für Superuser im Admin-Menü unter «juntagrico-pg» bzw. unter `/jpg/home`
   erreichbar. Die Berechtigung `juntagrico_pg.can_sql` keinem anderen Benutzer geben.

Danach die drei Stellen wieder auskommentieren und erneut deployen.

Lokal lässt sich die Konsole ohne Codeänderung nicht einschalten. Für einen kurzen Test die beiden Dateien wie
oben anpassen und die Änderung nicht committen.

## Linux

### Set your environment variables

The following environment variables can be defined:
| Key | Description | Default Value |
| --------------- | --------------- | --------------- |
| JUNTAGRICO_SECRET_KEY | Used by Django for cryptographic signing | - |
| JUNTAGRICO_DEBUG | Enables the debug mode of the instance (should not be used in production) | False |
| JUNTAGRICO_HTTPS_ONLY | Sends session and CSRF cookies only via HTTPS (when not in debug mode). Set to False for test systems that run via plain HTTP | True |
| JUNTAGRICO_DATABASE_NAME | The name of the Postgres database | gartenberg |
| JUNTAGRICO_DATABASE_USER | The user to connect to the database | - |
| JUNTAGRICO_DATABASE_PASSWORD | The password for the database user | - |
| JUNTAGRICO_DATABASE_HOST | The host where the database is running | - |
| JUNTAGRICO_DATABASE_PORT | The port of the database | 5432 |
| JUNTAGRICO_EMAIL_HOST | The hostname of the mailserver | - |
| JUNTAGRICO_EMAIL_USER | The user to connect to the mailserver | - |
| JUNTAGRICO_EMAIL_PASSWORD | The password of the email user | - |
| JUNTAGRICO_EMAIL_PORT | The port of the mailserver | 25 |
| JUNTAGRICO_EMAIL_TLS | Use a TLS connection to the mailserver | False |
| JUNTAGRICO_EMAIL_SSL | Use a SSL connection to the mailserver | False |
| BREVO_API_KEY_GARTENBERG | API key of the Brevo account GartenBerg (secret) | - |
| BREVO_API_KEY_IRENE | API key of the Brevo account Irene (secret) | - |
| BREVO_API_URL | Address of the Brevo API. Setting it enables Brevo in debug mode and on staging | https://api.brevo.com/v3, empty (Brevo disabled) in debug mode and on staging |

Note: 
 * JUNTAGRICO_EMAIL_TLS and JUNTAGRICO_EMAIL_SSL are mutually exclusive, you can only set one of them to true at any given time.
 * To startup an environment, you need to define JUNTAGRICO_SECRET_KEY and the JUNTAGRICO_DATABASE_* variables of a Postgres database (`tooling/docker.sh` does both). you can do this as follows under linux `export JUNTAGRICO_SECRET_KEY="password"`

### Run Juntagrico locally - demo data

This requires a docker installation.

Execute
```
tooling/docker.sh demo
```

It is started on port 8000. A mailtrap is started on port 8025 (stop with `tooling/docker.sh demo-stop`). Login with user "test", password "test".

### Run Juntagrico locally - production dump

```
tooling/docker.sh dump-up
```

This starts Postgres with the content of `dump/dump.sql`, the application on port 8000 and a mailtrap on port 8025 (stop with
`tooling/docker.sh dump-stop`). Login with your production user. If there is no dump yet, the latest one is downloaded
first, which requires SSH access to the server; `tooling/docker.sh dump-download` refreshes it.

### Test Cases

* Depotlisten sehen alle gleich aus wie in der vorherigen Version (alte Listen auf pCloud abgelegt)
* Neuregistrierung mit Mitbezüger. Informiert Koordi über neues Abo und neuen Anteilschein, Informiert Mitglied
* Login with existing user: test/test
* Arbeitseinsatz melden (E-Mail an Verantwortlichen wird gesendet)
* Neuen Einsatz erstellen
* Für Einsatz eintragen (E-Mail Bestätigung wird gesendet)
* Depot wechseln, Auf Liste bestätigen (Wird per Email bestätigt)
* Abo kündigen. Informiert Koordi per Mail
* Mitgliedschaft kündigen. Informiert Koordi per Mail
* Listen erzeugen mit Stichtag

## Release

Releases werden über den Workflow **Release** in GitHub Actions ausgelöst
(Actions → Release → *Run workflow*):

* **bump** — `patch` (Standard), `minor` oder `major`. Die neue Version wird
  aus dem höchsten `vX.Y.Z`-Tag berechnet, z.B. von `v5.1.2` zu `v5.1.3`,
  `v5.2.0` bzw. `v6.0.0`.

Der Text des Releases wird aus den Conventional Commits seit dem letzten
`v*`-Tag generiert und nach Typ gruppiert (Breaking Changes, Features, Fixes,
…). Lokal lässt sich der Text vorab prüfen mit:

```
tooling/release-notes.sh            # seit dem letzten Tag
tooling/release-notes.sh v5.0.0     # ab einem bestimmten Tag
```
