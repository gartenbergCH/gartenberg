# Betrieb

Was sich weder aus der Oberfläche noch aus den Spezifikationen unter `openspec/specs/` ergibt.

## Wiederkehrende Aufgaben

Ausgelöst werden sie vom stündlichen Cronjob «Mitglieder an Einsätze erinnern» des Hostings (`remind_members`), den GartenBerg
erweitert. **Wird dieser Cronjob ausgeschaltet, steht alles still, ohne Fehlermail.** Ob die Aufgaben laufen, zeigen die
«Aufgabenläufe» in der Datenverwaltung.

Wöchentliche Aufgaben laufen montags, monatliche am Ersten. Fällt der Cronjob dann aus, holt das nächste Auslösen derselben
Woche bzw. desselben Monats sie nach. **Nach einem Fehler laufen sie erst in der nächsten Woche bzw. im nächsten Monat wieder
von selbst**, deshalb nach dem Beheben unter «Aufgabenläufe» mit «Jetzt ausführen» starten.

Stündliche Aufgaben laufen bei jedem Auslösen, rund um die Uhr. Verpasste Stunden werden nicht nachgeholt, und nach einem
Fehler laufen sie in der nächsten Stunde von selbst wieder. **Bei Fehlern in Folge geht nur beim ersten eine Mail hinaus**,
die nächste erst wieder nach einem erfolgreichen automatischen Lauf. Ob die Störung behoben ist, zeigen die «Aufgabenläufe».

Von Hand: `./manage.py run_jobs <name>`, mit `--preview` nur als Vorschau. Neue Aufgaben werden in `gartenberg/scheduled.py`
registriert.

Fehlermails gehen an `CONTACTS['general']`, solange niemand die Berechtigung dafür hat. Ist der Mailserver nicht
erreichbar, holt das nächste Auslösen sie nach.

## Neue Prozessart einführen

Eine Prozessart ist ein Modul in `gartenberg/processes/types/`, registriert in dessen `__init__.py`. Die stündliche Aufgabe
startet nach dem Deployment **sofort** zu allen bestehenden Anlässen einen Prozess. Deshalb:

1. Vor dem Deployment mit dem Produktionsstand (`tooling/docker.sh dump-up`) unter «Aufgabenläufe» die Vorschau von «Prozesse
   abgleichen und starten» ausführen. Unerwartete Starts schliesst `candidates()` aus.
2. Deployen, samt `migrate`: Erst dieses legt die leeren Mailvorlagen an.
3. Unter «Mailvorlagen der Prozesse» Betreff, Text und Beilagen erfassen, bis alle «Ausgefüllt» sind. Bis dahin lassen sich
   Mails im Schritt von Hand schreiben, gehen aber ohne Beilagen hinaus.
4. Die neuen Prozesse in der Übersicht zuweisen (Filter «Nicht zugewiesen»).

**Hat niemand «Meldung nicht zugewiesener Prozesse erhalten», geht zu Prozessen ohne zuständige Person keine Mail hinaus, ohne
Fehlermail.** Dasselbe gilt, wenn die zuständige Person «Prozesse bearbeiten» verliert. Nur das Ergebnis von «Prozesse melden
und aufräumen» unter «Aufgabenläufe» nennt es. Neue und abgebrochene Prozesse bleiben vorgemerkt: Sobald jemand die
Berechtigung hat, meldet der nächste Lauf alle auf einmal.

Entfällt eine Mail, bleibt ihre Vorlage als nicht verwendet stehen und lässt sich löschen.

## Brevo

* **Einrichtung:** «Brevo-Konten» in der Datenverwaltung enthält je Konto die Nummern der Listen, die Schlüssel stehen in den
  Umgebungsvariablen. Vor dem Aktivieren und nach jeder Änderung die Vorschau ausführen.
* **`401 unauthorized`:** Der Schlüssel ist falsch oder die ausgehende IP-Adresse des Hostings nicht freigegeben; beides sieht
  gleich aus. Beim Konto Irene ist die IP-Beschränkung eingeschaltet
  ([Authorised IPs](https://app.brevo.com/security/authorised_ips)).
* **Staging und Debug-Modus:** Brevo ist abgeschaltet, ausser `BREVO_API_URL` ist gesetzt.

## Änderungen in der Datenverwaltung, die Code brauchen

Werte in `gartenberg/settings.py`:

* **Preis eines Abo-Typs:** den bisherigen Preis in `FORMER_SUBSCRIPTION_PRICES` ergänzen, sonst ändert sich der Aboumsatz
  vergangener Jahre.
* **Umbenennungen:** Korbgrössen und Abokategorien (`BASKET_SIZES`, `VEGETABLE_CATEGORY_NAME`, `FARM_PRODUCT_CATEGORY_NAME`),
  das Depot Telli (`TELLIDEPOT_NAME`), das Paket «Einsatz nachholen» (`CATCH_UP_BUNDLE_NAME`) und die Jobarten der
  Ernteverteilung (`DISTRIBUTION_JOB_TYPES`, angezeigter Name) werden am Namen erkannt.

## Verfrühte Arbeitseinsätze nachtragen

Vergangene Einsätze lassen sich in der Datenverwaltung nur mit der juntagrico-Berechtigung «kann vergangene Jobs editieren»
(`juntagrico.can_edit_past_jobs`) erfassen oder verschieben.

## Login-Sperre aufheben

In der Datenverwaltung unter «Axes» → «Access attempts» den Eintrag löschen, oder `manage.py axes_reset_ip <ip>` bzw.
`manage.py axes_reset`. Die Client-IP stimmt nur mit genau einem Proxy vor der Applikation (`gartenberg/auth.py`); kommt
einer dazu, sperren sich sonst alle gegenseitig.

## API-Token

Einsehbar für Superuser unter «Api tokens». Es gibt Zugriff auf Personendaten aller Mitglieder, also wie ein Passwort
behandeln. Erneuern: Datensatz löschen und `./manage.py migrate` ausführen. Aufrufe stehen 90 Tage unter «API-Zugriffe».

```
curl -H "Authorization: Bearer <token>" "https://<host>/api/bills?paid=false&limit=50"
```

## SQL-Konsole

Die Konsole führt beliebiges SQL aus. Wer sie benutzen darf, kann alle Daten ändern und sich zum Superuser machen. Deshalb nur
kurz einschalten, etwa um Daten bei einer Migration zu korrigieren:

1. In `gartenberg/settings.py` `'juntagrico_pg'` in `INSTALLED_APPS` und den gleichnamigen Logger einkommentieren.
2. In `gartenberg/urls.py` die Zeile mit `juntagrico_pg.urls` einkommentieren.
3. Deployen. Superuser finden sie unter `/jpg/home`. `juntagrico_pg.can_sql` niemandem zuweisen.
4. Danach alles wieder auskommentieren und deployen.

## Umgebungsvariablen

| Variable | Bedeutung | Standard |
| --- | --- | --- |
| `JUNTAGRICO_SECRET_KEY` | Schlüssel für Django (zwingend) | - |
| `JUNTAGRICO_DEBUG` | Debug-Modus, nicht in der Produktion | `False` |
| `JUNTAGRICO_STAGING` | `1` schaltet Mailversand und Brevo ab | - |
| `JUNTAGRICO_HTTPS_ONLY` | Cookies nur über HTTPS; `False` für Testsysteme mit HTTP | `True` |
| `JUNTAGRICO_EXAMPLE_PROCESS` | `1` schaltet den Beispielprozess ein, nur für Demo und E2E-Tests | - |
| `JUNTAGRICO_DATABASE_NAME`, `_USER`, `_PASSWORD`, `_HOST`, `_PORT` | Postgres-Datenbank | Name `gartenberg` |
| `JUNTAGRICO_EMAIL_HOST`, `_USER`, `_PASSWORD`, `_PORT` | Mailserver | Port `25` |
| `JUNTAGRICO_EMAIL_TLS`, `JUNTAGRICO_EMAIL_SSL` | Verschlüsselung, höchstens eine davon `True` | `False` |
| `BREVO_API_KEY_GARTENBERG`, `BREVO_API_KEY_IRENE` | API-Schlüssel der Brevo-Konten (geheim) | - |
| `BREVO_API_URL` | Adresse der Brevo-API | Produktion: `https://api.brevo.com/v3`, sonst leer |
| `GARTENBERG_LOG_FILE` | Logdatei | `gartenberg.log` |
| `DJANGO_LOG_LEVEL` | Log-Level | `INFO` |
