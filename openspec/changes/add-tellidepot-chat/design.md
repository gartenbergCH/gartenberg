# Design

## Context

Motivation siehe proposal.md. Befunde aus gartenberg-dashboard, juntagrico 2.1.3, juntagrico-paas (Code des Hostings) und dem lokalen Produktionsdump vom 28.12.2026:

- **Hosting:** Cronjobs lassen sich nur aus einer festen Liste wählen (`CRONJOBS` in den Einstellungen von juntagrico-paas). Jeder startet mit `docker exec <app> python -m manage <kommando>`. Für GartenBerg aktiv sind `remind_members --skip-checks` (stündlich, Minute 17), `generate_depot_list --future` (23:45) und `clearsessions` (04:00).
- `generate_depot_list` sendet zwar am Schluss das Signal `called`, bricht aber wegen `DEPOT_LIST_GENERATION_DAYS = []` ohne `--force` vorher ab.
- Django nimmt bei gleichnamigen Kommandos jenes der App, die in `INSTALLED_APPS` zuerst steht (`get_commands`). `gartenberg` steht vor `juntagrico`, aber nach `django.contrib.sessions`.
- juntagrico hat bereits ein Menü «Depots» (`menu/admin/depots.html`). Es erscheint nur für Depot-Koordinierende und umschliesst seinen Block `sub` mit dieser Bedingung.
- `Member.objects.by_permission(codename)` findet Zuweisungen am Benutzer und über Gruppen, keine Superuser, aber auch deaktivierte Mitglieder.
- Das Depot heisst «Aarau Telli» und hat 27 Personen, eine weitere beginnt später. 24 der 27 haben keine Mobilnummer.
- Das Dashboard speichert je Person einen von sechs Status und führt ihn bei jedem Seitenaufruf und täglichen Lauf nach.

## Goals / Non-Goals

**Goals:** Eine neue tägliche Aufgabe braucht nur eine Funktion mit Registrierung; Abgleichsregeln, die sich ohne Mail und HTTP testen lassen.

**Non-Goals:** Aufgabenwarteschlange (Celery und Ähnliches), Zeitpläne in der Datenverwaltung, Startknopf im UI, externer Überwachungsdienst, eine allgemeine Lösung für Chats anderer Depots.

## Decisions

### Aufgaben

**`remind_members` erweitern statt eigener Cronjob.** `gartenberg/management/commands/remind_members.py` leitet von juntagricos Kommando ab, ruft `super().handle()` auf und danach, in `finally`, die fälligen Aufgaben. Das Überschreiben nach App-Reihenfolge ist ein dokumentierter Erweiterungspunkt von Django. Stündlich ist ideal: Jede Aufgabe hat ihre eigene Startstunde, und ein Ausfall wird in der nächsten Stunde aufgeholt. Ein Test prüft, dass Django wirklich das eigene Kommando auflöst. Alternativen:

- Eintrag «GartenBerg-Aufgaben» in juntagrico-paas, wie es ihn für ortoloco und mehalsgmues gibt: die ausdrücklichere Lösung, hängt aber von Merge und Deployment durch Dritte ab. Bleibt möglich: Der Eintrag riefe `run_jobs` auf, und das überschriebene `remind_members` entfiele.
- `clearsessions` überschreiben: nur einmal täglich, und `gartenberg` müsste in `INSTALLED_APPS` vor `django.contrib.sessions` rücken.
- `generate_depot_list` oder sein Signal: läuft heute ins Leere, siehe oben.
- HTTP-Endpunkt mit Aufruf von der eigenen VM: weiteres Secret, öffentlicher Endpunkt, bleibende Abhängigkeit.
- Zeitplaner im Webprozess: läuft in jedem gunicorn-Worker und endet mit ihm.

**Paket `gartenberg/jobs/`:**

| Modul | Inhalt |
|---|---|
| `registry.py` | Dekorator `@daily_job(name, label, hour)`, Datenklasse `Job`, `Job.due_date(now)` (heute ab der Startstunde, sonst `None`) |
| `runner.py` | `run_due_jobs()`, `run_job(job)`, Protokoll, Fehlermail, Aufräumen |

Fachliche Aufgaben stehen im Modul ihres Themas (`tellidepot.py`) und geben einen Ergebnistext zurück; Fehler sind Ausnahmen. `GartenbergConfig.ready()` lädt sie mit `autodiscover_modules('scheduled')` aus einem Modul `gartenberg/scheduled.py`, das nur die Registrierungen enthält. Wöchentliche und monatliche Aufgaben kommen später als weitere Fälligkeitsregel in `due_date` dazu; vorerst wird nur gebaut, was gebraucht wird.

**Modell `JobRun`** mit `job`, `due_date` (leer bei Start von Hand), `started_at`, `finished_at`, `status`, `result`. Ein `UniqueConstraint` auf `(job, due_date)` ist die Sperre: Zuerst wird der Lauf angelegt, bei `IntegrityError` läuft er schon oder ist erledigt. Die Datenbank garantiert so «höchstens einmal», auch wenn der Prozess mitten im Versand stirbt; der Eintrag bleibt dann auf «läuft» stehen. Höchstens einmal ist hier besser als mindestens einmal: Die Meldung kommt am nächsten Tag ohnehin wieder, doppelte Mails stören.

Der Lauf wird ausserhalb einer umschliessenden Transaktion angelegt und abgeschlossen, damit ein Rollback der Aufgabe das Protokoll nicht mitnimmt. Einträge älter als 90 Tage löscht der Runner, wie `ApiAccessLog`. In der Datenverwaltung ist das Modell schreibgeschützt.

**Fehlermail** an `CONTACTS['general']` über juntagricos `EmailBuilder` mit eigenem Template, das keine Anrede einer Person braucht (Empfänger als Tupel `(adresse, None)`). Scheitert sie, wird das geloggt und der ursprüngliche Fehlergrund bleibt im Protokoll. Der vollständige Stacktrace geht ins Log, in Protokoll und Mail steht nur die Meldung der Ausnahme.

**Kommando `run_jobs`:** ohne Argument die fälligen Aufgaben, mit Name genau diese sofort (`due_date` leer). Dient Tests, Demo und einem allfälligen späteren Cronjob.

**Startstunde 6**, bei Minute 17 also um 06:17. Verglichen wird mit `timezone.localtime()`.

### Tellidepot

**Status ableiten statt speichern.** Gespeichert wird nur, was ausserhalb der Betriebsdaten bekannt ist, nämlich was im Chat steht:

```
TellidepotChatEntry
  member       OneToOne -> Member, null, on_delete=SET_NULL
  name, email  Stand bei der letzten Bestätigung
  chat_number  im Chat eingetragene Nummer, leer bei «kein WhatsApp»
  no_whatsapp  bool
  confirmed_at
```

| | gehört zum Depot | pausiert | weder noch |
|---|---|---|---|
| kein Eintrag | Einzutragen | (fehlt) | (fehlt) |
| Eintrag, gleiche Nummer | Eingetragen | Eingetragen | Auszutragen |
| Eintrag, andere Nummer | Nummer geändert | Nummer geändert | Auszutragen |
| `no_whatsapp` | Kein WhatsApp | Kein WhatsApp | (fehlt) |

Austragen und Zurücksetzen löschen den Eintrag. Damit entfallen das Nachführen bei jedem Aufruf (Schreiben bei GET), die Status «ausgetragen» und «auszutragen» sowie unnötig aufbewahrte Personendaten. Ein vorübergehender Datenfehler, etwa ein umbenanntes Depot, hinterlässt keine falschen Status. Wie `DepotChange` leitet das Modell seinen Status aus Tatsachen ab. Ein `CheckConstraint` stellt sicher, dass genau eines von `chat_number` und `no_whatsapp` gesetzt ist.

**`SET_NULL` statt `CASCADE`:** Ein gelöschtes Mitglied steht noch im Chat. Name und E-Mail-Adresse liegen deshalb als Kopie vor. Verwaiste Einträge mit `no_whatsapp` haben keinen Nutzen, die tägliche Aufgabe löscht sie als Erstes, vor der Prüfung des Depots.

**Modul `gartenberg/tellidepot.py`:** `chat_overview(today)` lädt Zugehörige, Pausierende und Einträge in konstant vielen Abfragen und liefert die Zeilen mit Status; Seite und Mail verwenden beide nur diese Funktion. Fehlt das Depot (`TELLIDEPOT_NAME = 'Aarau Telli'` in `settings.py`, wie `CATCH_UP_BUNDLE_NAME`), wirft sie `TellidepotMissing`.

**Eigene Datumsbedingung statt `joined()`:** juntagrico zählt den Austrittstag dort nicht mehr mit, obwohl der Hilfetext am Feld «Letzter Tag an dem Abo bezogen wird» lautet. Übernommen wird die Regel des Dashboards, die den letzten Tag einschliesst. Alle Bedingungen gehören in einen einzigen `filter()` auf `SubscriptionMembership`, sonst vermischt Django verschiedene Mitgliedschaften einer Person.

**Nummer:** `Member.get_phone()` statt eigener Regel; es überspringt auch Platzhalter wie «000». Vergleich über eine normalisierte Form wie im Dashboard (`WhatsappNummer`).

**Bestätigen:** ein POST-Endpunkt `manage/depot/telli/confirm` mit Aktion, Mitglied oder Eintrag und angezeigter Nummer. In einer Transaktion mit `select_for_update` wird der Status neu bestimmt; passt er nicht zur Aktion oder weicht die Nummer ab, folgt nur ein Hinweis. Zwei gleichzeitige erste Bestätigungen fängt die Eindeutigkeit von `member` ab. Danach immer Redirect.

**Berechtigung** `gartenberg.manage_tellidepot` («Tellidepot verwalten») an `TellidepotChatEntry` mit `default_permissions = ()`. Ein Trägermodell wie bei den Kennzahlen ist nicht nötig, weil es hier eine Tabelle gibt. Die Einträge erscheinen nicht in der Datenverwaltung; geändert wird nur auf der Seite.

**Menü:** `menu/admin/depots.html` vollständig überschreiben, mit der Bedingung «koordiniert ein Depot oder hat die Berechtigung». Ein zweites Menü «Depots» über `register_admin_menu` stünde für Depot-Koordinierende doppelt da. Ein Erweitern des Blocks `sub` genügt nicht, weil juntagricos Bedingung ihn umschliesst. Der Routenname `manage-depot-telli` enthält `manage-depot` und klappt das Menü auf.

**Seite:** erweitert `juntagrico/manage/base.html` (Sortierung, Suche, «E-Mails kopieren»). Knöpfe je Zeile als kleine Formulare mit CSRF-Token.

**Empfänger:** `Member.objects.by_permission('manage_tellidepot').active().filter(user__is_active=True)`. So wählt auch juntagrico die Empfänger seiner Benachrichtigungen, ergänzt um den Ausschluss deaktivierter Konten. Ohne Empfänger ist der Lauf erfolgreich mit entsprechendem Ergebnis; das ist der normale Zustand vor der Einführung.

**Mail** als Text über `EmailBuilder` mit `juntagrico/mails/admin/base.txt` als Basis, wie juntagricos übrige Benachrichtigungen. Das Dashboard versendet HTML-Tabellen; bei wenigen Zeilen lohnt sich ein eigener HTML-Versand nicht.

## Risks / Trade-offs

- [Jemand schaltet «Mitglieder an Einsätze erinnern» im Hosting aus] → Aufgaben stehen still, ohne Fehlermail. README nennt die Abhängigkeit; das Protokoll zeigt den letzten Lauf.
- [juntagrico ändert `remind_members` oder das Menü `depots.html`] → Das Kommando wird abgeleitet und nicht kopiert. Das Menü ist eine Kopie; Tests zu beiden schlagen bei Abweichungen an.
- [Lauf bricht ab, etwa durch ein Deployment um 06:17] → an diesem Tag keine Meldung, am nächsten wieder. Bewusst, siehe «höchstens einmal».
- [Viele Aufgaben verlängern den stündlichen Aufruf] → Die Erinnerungen laufen zuerst und sind nicht betroffen.
- [Doppelte Meldung, solange das Dashboard weiterläuft] → Schritt 5 im Migration Plan.
- [Bestätigung ohne Änderung im Chat oder umgekehrt] → nicht erkennbar, wie heute; WhatsApp bietet dafür keine Schnittstelle.

## Migration Plan

1. Im Dashboard offene Austritte erledigen und eine Liste der als «kein WhatsApp» markierten Personen bereithalten.
2. Deployment mit Migration. Solange niemandem die Berechtigung zugewiesen ist, geht keine Meldung hinaus.
3. Als Superuser auf der neuen Seite jede Person einmal bestätigen oder als «Kein WhatsApp» markieren.
4. «Tellidepot verwalten» den zuständigen Personen oder einer Gruppe zuweisen. Ab dem nächsten Morgen kommt die Meldung.
5. Im Dashboard den Teilschritt «Tellidepot» der täglichen Aufgabe und die Seite entfernen (dort umzusetzen).

Rückbau durch Zurücksetzen des Codes; `remind_members` ist dann wieder jenes von juntagrico. Das Dashboard bleibt bis Schritt 5 nutzbar.
