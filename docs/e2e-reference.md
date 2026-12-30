* make sure to take screenshots at key moments for all tests that you write.

# E2E Test Lessons Learned

Nicht-offensichtliche Fallstricke aus der Implementierung der Playwright E2E Tests für GartenBerg / Juntagrico.

---

## Cookie-Consent-Banner

Juntagrico zeigt beim ersten Seitenaufruf einen Cookie-Consent-Banner, der Elemente am unteren Rand überlagert und Klick-Aktionen blockiert. Deshalb wird der Cookie vor dem ersten Seitenaufruf im Browser-Kontext gesetzt:

```python
context.add_cookies([{"name": "cookieconsent_status", "value": "dismiss", ...}])
```

Das erledigt `new_context(browser)` in `conftest.py`. Eigene Kontexte immer damit erstellen, nie mit
`browser.new_context(...)`.

---

## Statistik-Skript des Produktionsservers

Jede Seite lädt ein Skript von `statistics.gartenberg.ch`. Ist der Server nicht erreichbar, wartet `page.goto` bis zum
30-s-Timeout auf `load`, und Tests, die auf Konsolenfehler prüfen, schlagen fehl (`ERR_CONNECTION_REFUSED`).
`new_context(browser)` ersetzt das Skript deshalb durch ein leeres. Neue Fremdressourcen dort ebenfalls abfangen.

---

## Bootstrap 4 Custom Checkboxes

Juntagrico rendert Checkboxen als Bootstrap 4 Custom Controls mit `opacity: 0` auf dem `<input>`. Playwright kann sie nicht normal klicken; `label.click()` trifft oft einen Link im Label-Text.

**Fix:** `force=True` auf dem Hidden-Input:

```python
page.locator("input[name='agb']").check(force=True)
```

---

## bootstrap-input-spinner

Auf den Seiten für Subscription-Auswahl (`/subscription/create/parts/`, ab 2.0), Anteilscheine im Wizard (`/subscription/create/shares/`) und Shares (`/my/share/manage/`) versteckt die `bootstrap-input-spinner`-Bibliothek das native `<input type="number">`. Playwright kann es nicht füllen.

**Fix:** Den `+`-Button des Spinners anklicken:

```python
page.wait_for_load_state("networkidle")  # Spinner muss initialisiert sein
page.locator(".btn-increment").first.click()
```

---

## MailHog MIME-Struktur

MailHog liefert für einfache (nicht-Multipart) E-Mails `"MIME": null` zurück. `msg.get("MIME", {})` gibt in diesem Fall `None` zurück, nicht `{}`.

**Fix:** Immer `or {}` als Fallback verwenden:

```python
mime = msg.get("MIME") or {}
parts = mime.get("Parts") or []
```

---

## Docker Container-Wiederverwendung / E-Mail-Kollision

Docker Compose löscht Container bei `--abort-on-container-exit` nicht. Beim nächsten `up` läuft derselbe Container weiter — die Datenbank enthält dann noch den Benutzer vom vorherigen Run.

**Fixes:**
1. Pro Run eine eindeutige E-Mail generieren (`uuid.uuid4()`) — bereits in `conftest.py`.
2. `--force-recreate` in `docker compose up` erzwingt neue Container, die Datenbank liegt im RAM und ist damit leer — bereits in `tooling/docker.sh e2e`.

---

## Django Admin Autocomplete (Select2)

Das Admin-Formular für Wiederkehrende Einsätze rendert das `type`-Feld als Select2-Widget. Das eigentliche `<select>` hat `aria-hidden="true"` — `select_option()` schlägt darauf fehl.

**Fix:** Den sichtbaren Select2-Trigger anklicken und auf AJAX-Ergebnisse warten:

```python
self.page.locator(".field-type .select2-selection--single").click()
first_option = self.page.locator(".select2-results__option:not(.select2-results__option--disabled)").first
first_option.wait_for(state="visible", timeout=10000)
first_option.click()
```

---

## `get_by_role("button", name=...)` ist kein exakter Match

Playwright's `name=`-Parameter bei `get_by_role` ist standardmässig ein Substring-Match. Im Django-Admin gibt es drei Submit-Buttons ("Sichern", "Sichern und neu hinzufügen", …), und `name="Sichern"` trifft alle drei → strict mode violation.

**Fix:** `exact=True` verwenden:

```python
page.get_by_role("button", name="Sichern", exact=True).click()
```

---

## `window.confirm` überschreiben statt `page.on("dialog", ...)`

`initJob.js` ruft `window.confirm()` beim Absenden des Job-Formulars auf. `page.on("dialog", lambda d: d.accept())` hat eine Race Condition im Playwright-Sync-API: der Default (Dismiss) kann greifen, bevor der Python-Callback läuft.

**Fix:** `window.confirm` vor dem Klick direkt überschreiben:

```python
page.evaluate("window.confirm = () => true")
```

---

## `expect_response` auf GET statt POST bei Redirect-Formularen

Nach einem erfolgreichen POST antwortet der Server mit 302. Zwischen dem Empfang dieser 302-Antwort und dem Start des Follow-up-GETs gibt es eine kurze Phase, in der die Seite scheinbar im Idle-Zustand ist. Auf langsamen CI-Runnern kann `wait_for_load_state("networkidle")` in dieser Lücke feuern und zu früh zurückkehren.

**Fix:** Auf die GET 200-Antwort des Redirect-Ziels warten (nicht die POST-302):

```python
with page.expect_response(
    lambda r: "/my/jobs/" in r.url and r.request.method == "GET" and r.status == 200
):
    page.get_by_role("button", name="Bestätigen").click()
page.wait_for_load_state("networkidle")
```

---

## Das Benutzermenü wird zweimal gerendert

`base.html` bindet `juntagrico/menu/navigation.html` zweimal ein: einmal in der zugeklappten
Navbar für kleine Bildschirme (`d-md-none`) und einmal in der Seitenleiste (`d-none d-md-block`).
Ein Menü-Locator trifft damit immer zwei Elemente; `.first` ist das **ausgeblendete** aus der
Navbar. `inner_text()` funktioniert darauf noch, `click()` läuft in einen 30s-Timeout
("element is not visible").

**Fix:** Im Selektor auf sichtbare Elemente einschränken:

```python
page.locator(".main-menu a[href='/jb/user_bills']:visible").first.click()
```

---

## Django ForeignKey-Select: Index 0 ist die Leer-Option

Wenn ein Formularfeld ein `ForeignKey` mit `blank=True, null=True` ist, rendert Django automatisch eine leere Option als erste Wahl:

```html
<option value="">---------</option>
<option value="1">Ernten</option>
<option value="2">Jäten</option>
```

`select_option(index=0)` wählt deshalb die leere Option, nicht den ersten echten Wert. Für den ersten echten Eintrag `index=1` verwenden.

---

## `SignupView` loggt authentifizierte User aus

Juntagrico's `SignupView.dispatch` ruft `logout(request)` auf, wenn ein bereits eingeloggter
User `/my/signup/` besucht. Der Effekt ist tückisch: die Seite selbst lädt ohne Fehler (sie ist
öffentlich), aber die Session des eingeloggten Users wird ungültig. Der Schaden zeigt sich erst
beim **nächsten** Test, der dieselbe `admin_context`- oder `member_context`-Session verwendet —
dort schlägt dann ein scheinbar unverwandter Test mit einer Redirect-auf-Login-Seite fehl.

**Fix:** Niemals `admin_page` oder `member_page` für `/my/signup/` verwenden. Stattdessen einen
frischen anonymen Browser-Kontext mit dem `playwright`-Fixture erstellen:

```python
@contextmanager
def _anon_page(playwright: Playwright) -> Page:
    browser = playwright.chromium.launch(headless=True)
    context = new_context(browser)
    page = context.new_page()
    try:
        yield page
    finally:
        page.close()
        context.close()
        browser.close()
```

---

## Juntagrico `auth.User.username` ist nicht die E-Mail

Juntagrico erstellt den Django-`auth.User` mit einem zufällig generierten Username nach dem
Schema `{slugify(first_name)}_{slugify(last_name)}_{random_seed}` (max. 30 Zeichen), z.B.
`e2e_testperson_a3f9c1b2`. Die E-Mail-Adresse steckt am `Member`-Model (`member.email`),
**nicht** am `auth.User` — das Feld `auth.User.email` bleibt leer.

**Konsequenz:** Jede Suche oder Abfrage, die nach dem User über die E-Mail-Adresse sucht
(z.B. django-impersonate Search), findet nichts. Stattdessen nach dem slugifizierten
Nachnamen suchen, der fix im generierten Username enthalten ist:

```python
# Nicht: page.navigate_search(MEMBER_EMAIL)  → keine Treffer
page.navigate_search(MEMBER_LAST.lower())    # trifft 'e2e_testperson_...' via username__icontains
```

Login funktioniert trotzdem mit der E-Mail, weil Juntagrico einen eigenen
`AuthenticateWithEmail`-Backend registriert, der über `Member.objects.get(email=...)` geht.

---

## Django-Admin "Sichern" leitet auf Changelist weiter, nicht auf Change-Formular

Der Standard-Submit-Button "Sichern" im Django-Admin speichert das Objekt und leitet
**zurück zur Changelist** (`/admin/app/model/`). Das Change-Formular ist danach nicht
mehr aktiv — `input[name='slots']` oder andere Felder existieren auf der Changelist nicht.

**Konsequenz:** Assertions auf Formularfeld-Werte nach `save()` schlagen mit Timeout fehl,
obwohl der Save erfolgreich war (Success-Banner ist auf der Changelist sichtbar, daher gibt
`was_saved_successfully()` trotzdem `True` zurück).

**Fix:** Entweder "Sichern und weiter bearbeiten" verwenden (hält den User auf dem
Change-Formular), oder die Assertions gegen den **Changelist-Inhalt** richten:

```python
# Changelist-Inhalt prüfen (nach normalem "Sichern")
assert "5" in admin_page.content()       # Slot-Wert taucht in der Listenzeile auf
assert "2027" in admin_page.content()    # Jahr taucht in der Listenzeile auf
```

---

## Subscription-Single-View für bestellte Abos rendert keinen Seiteninhalt

`/my/subscription/{id}/` für ein noch **nicht aktiviertes** Abo (z.B. Startdatum 2027,
Status "ordered") liefert HTTP 200 und hat `<body id="subscription-single">`, aber der
eigentliche Seiteninhalt (Depot-Name, Abo-Bestandteile, etc.) fehlt im HTML — der Body
ist nach dem Cookie-Consent-Skript leer.

**Konsequenz:** Assertions wie `assert depot_name in member_page.content()` schlagen fehl,
auch wenn das Abo korrekt angelegt ist und der Depot-Name in der Datenbank stimmt.

**Kein Fix nötig** — das ist das erwartete Server-Rendering. Depot- und Abo-Informationen
für bestellte (zukünftige) Abos müssen über eine andere Route geprüft werden, z.B. über
die Depot-Detailseite (`/my/depot/{id}/`) oder die Admin-Abo-Übersicht.

---

## `/my/memberjobs` filtert per Default auf das aktuelle Geschäftsjahr

`BusinessYearForm` setzt `year = get_business_year()` (= aktuelles Jahr), wenn kein
GET-Parameter übergeben wird. Test-Jobs mit Datum 2027+ werden daher nicht angezeigt,
obwohl die Assignments in der DB existieren.

**Wichtig:** Der Vergleich `latest != current` reicht nicht. Wenn der Member nur Assignments
in 2027 hat, ist 2027 die einzige Choice — aber `self.data['year']` = '2026' ist ungültig,
`is_valid()` = False, und die Tabelle zeigt nichts. Das Select rendert trotzdem '2027' als
aktuellen Wert, weil es die einzige Option ist. `input_value()` gibt also '2027' zurück,
obwohl die Seite leer ist. Deshalb immer mit dem year-Parameter neu navigieren:

```python
options = year_select.evaluate("el => Array.from(el.options).map(o => o.value).filter(v => v)")
if options:
    self.page.goto(f"/my/memberjobs?year={max(options, key=int)}")
    self.page.wait_for_load_state("networkidle")
```

---

## DataTables `tbody` ist nach `networkidle` noch nicht gerendert

`wait_for_load_state("networkidle")` feuert, sobald keine ausstehenden Netzwerkanfragen mehr
laufen — DataTables kann danach noch client-seitig initialisieren: Es entfernt alle `<tr>` aus
dem DOM und rendert nur die aktuelle Seite neu. Auf einem langsamen CI-Runner kann `.count()`
oder `.inner_text()` in diesem Zwischenzustand aufgerufen werden und gibt 0 zurück, obwohl die
Daten vorhanden sind.

**Fix:** `wait_for(state="visible", timeout=10000)` statt `.count() > 0` verwenden:

```python
try:
    self.page.locator("#assignments-table a:has-text('Ernten')").wait_for(
        state="visible", timeout=10000
    )
    return True
except Exception:
    return False
```

Dieses Muster gilt für alle DataTables-Tabellen, auf denen nach dem Navigieren sofort
Assertions gemacht werden.

---

## jpg SQL-Ergebnis ist eine ASCII-Tabelle, kein reiner Text

`AdminPgPage.execute_sql()` liest den Inhalt von `textarea#textarea_id` aus. jpg rendert
das Ergebnis als ASCII-Tabelle:

```
+----------+
| COUNT(*) |
+==========+
| 8        |
+----------+
ROWS: -1
```

`line.strip().isdigit()` findet daher keine Treffer — die Zahl steht zwischen Pipes.

**Fix:** Regex auf Tabellenzellen anwenden:

```python
import re
cell_values = re.findall(r'\|\s*(\d+)\s*\|', result)
count = int(cell_values[0])
```

---

## Einsatzmeldungs-Listen: zwei `<tr>` pro Anfrage

`assignment_request/list.html` und `request.html` rendern pro Anfrage **zwei** Zeilen: die
Datenzeile (Datum, Status, Aktionen) und darunter eine Zeile `tr.ar-assignment-request-description`
mit Beschreibung und Antwort. Eine Anfrage lässt sich also nicht über die Datenzeile
identifizieren — die eindeutige Beschreibung steht in der *nächsten* Zeile.

CSS kennt keinen Vorgänger-Selektor, deshalb per XPath von der Beschreibung zurückgehen:

```python
description_row = page.locator(
    "xpath=//tr[contains(@class, 'ar-assignment-request-description')]"
    f'[contains(., "{description}")]'
)
data_row = description_row.locator("xpath=preceding-sibling::tr[1]")
```

Damit das eindeutig bleibt, im Test eine Beschreibung mit `uuid` erzeugen.

Die Statusspalte hat je nach Liste einen anderen Index: in der Sicht der verantwortlichen
Person `td` Nr. 4 (Einsatz vom | Von | Abgesprochen mit | Status), beim Mitglied Nr. 3
(ohne Spalte "Von"). Ist eine Anfrage bestätigt, ist der Status ein Link auf den automatisch
erzeugten Einsatz — ein guter Beleg dafür, dass die Anrechnung wirklich entstanden ist.

---

## Einsatzmeldung: Datum darf nicht in der Zukunft liegen

Seit juntagrico-assignment-request 2.0.1 lehnt das Formular ein `job_time` in der Zukunft ab
("Das Datum darf nicht in der Zukunft liegen."). Der Submit führt dann zu keinem Redirect, und
`expect_response` auf den GET 200 läuft in einen Timeout statt einer sprechenden Fehlermeldung.

**Fix:** Als Datum heute 00:00 verwenden (`date.today().strftime("%Y-%m-%dT00:00")`). Das liegt
immer in der Vergangenheit und — anders als "gestern" — auch am ersten Tag des Geschäftsjahrs
noch in der laufenden Saison, sodass die beurteilte Anfrage in der Mitgliederliste sichtbar bleibt.

---

## DataTables: leere Tabelle hat trotzdem eine `<tr>`

Ist eine DataTables-Tabelle leer, rendert DataTables eine Platzhalterzeile mit einer einzigen
`colspan`-Zelle ("Keine Daten vorhanden"). `#filter-table tbody tr` liefert dann `1` statt `0`
— eine Assertion wie "nach dem Veröffentlichen ist die Liste leer" schlägt fehl, obwohl sie
inhaltlich stimmt.

**Fix:** Nur Zeilen mit mehr als einer Zelle zählen:

```python
return self.page.locator("#filter-table tbody tr:has(td:nth-child(2))").count()
```

---

## juntagrico-billing: Rechnungserzeugung braucht den Settings-Singleton

`create_bills_for_items()` liest den MwSt-Satz über `Settings.objects.first().vat_percent`.
Fehlt der Buchhaltungs-Einstellungs-Singleton, endet `POST /jb/bills_generate` in einem
`AttributeError: 'NoneType' object has no attribute 'vat_percent'` (HTTP 500). Weder
`generate_testdata` noch die Billing-Migrationen legen ihn an.

Beim Anlegen über den Admin gibt es eine Reihenfolge-Abhängigkeit: `Settings.default_paymenttype`
und `Settings.balancing_paymenttype` sind zwar `null=True`, aber **nicht** `blank=True` — im
Admin-Formular sind sie damit Pflichtfelder. Es muss also zuerst eine `PaymentType` existieren:

```python
page.ensure_payment_type("E2E Bank")   # zuerst
page.ensure_accounting_settings()      # danach
```

Ausserdem braucht es ein `BusinessYear` **mit Namen** — `bills_setyear` legt den Namen in der
Session ab und `BusinessYear.objects.by_name()` liest ihn wieder aus.

---

## DataTables: alphabetische Sortierung ist nicht chronologisch

Die Jobs-Tabelle (`#filter-table`) hat keine `data-order`-Attribute auf den Datumszellen. DataTables sortiert deshalb alphabetisch nach dem Zellentext (`"D d.m.Y"`, z.B. `"Di 01.06.2027"`). Das Tageskürzel steht vorne — `"Di"` (Dienstag) < `"Do"` (Donnerstag) — daher landet ein Dienstag-2027-Job **vor** einem Donnerstag-2026-Job in der sortierten Tabelle.

**Konsequenz:** Den ersten DOM-Row zu nehmen reicht nicht. Stattdessen alle Rows scannen, das kleinste zukünftige Datum bestimmen und den Job über seinen `href` (nicht über die DOM-Position) ansprechen — so in `JobsPage._nearest_future_job_href()` implementiert.

---

## `<body id>` ist der View-Name — Element-ids dürfen nicht gleich heissen

`base.html` rendert `<body id="{{ request|view_name }}">`, also den URL-Namen der View. Eine
eigene Seite unter `path(..., name='job-participants')` darf ihrer Tabelle deshalb nicht
`id="job-participants"` geben — der Selektor `#job-participants` trifft dann zwei Elemente und
Playwright bricht mit "strict mode violation" ab.

```python
# Nicht: <table id="job-participants">  → kollidiert mit <body id="job-participants">
page.locator("#job-participants-table")
```

## Zwischenablage gibt es nur im "secure context"

`navigator.clipboard` existiert nur unter HTTPS oder `localhost`. Die E2E-Tests laufen über
`http://juntagrico:8000`, dort ist `navigator.clipboard` `undefined` und jeder Kopier-Button
(«E-Mails kopieren» usw.) wirft beim Klick einen Fehler. Auch `grant_permissions(["clipboard-read"])`
hilft dann nicht.

**Fix:** Vor dem Seitenaufruf `writeText` per Init-Script abfangen und den Text auslesen:

```python
page.add_init_script(
    "Object.defineProperty(navigator, 'clipboard', {value: {"
    "writeText: text => { window.__copied = text; return Promise.resolve() }}})"
)
```

## Adminmenü-Einträge stehen zweimal im DOM

`base.html` bindet `juntagrico/menu/navigation.html` zweimal ein: eingeklappt in der Navbar
(`d-md-none`) und in der Sidebar (`d-none d-md-block`). `.first` trifft den unsichtbaren
Navbar-Treffer und läuft in einen Klick-Timeout ("element is not visible"). Nur der sichtbare
Treffer ist anklickbar — und ein `id` im Menü-Template wäre ohnehin doppelt vergeben, deshalb
eine Klasse verwenden:

```python
page.locator(".menu-job-participants:visible").first.click()
```

## Django-Admin: Change-URL hat einen Query-String

Wer im Admin aus einer gefilterten Changelist (`?q=...`) ein Objekt öffnet, landet auf
`/admin/.../<id>/change/?_changelist_filters=q%3D...`. Das Glob `wait_for_url("**/change/")` passt
darauf nicht und läuft in den 30-s-Timeout.

**Fix:** Mit Regex warten: `page.wait_for_url(re.compile(r"/admin/juntagrico/subscription/\d+/change/"))`.

## Depotlisten inhaltlich prüfen (PDF)

Die erzeugten Listen sind PDFs unter `/list/<name>` (z.B. `/list/depotlist`). Mit der Sitzung der Seite
laden (`page.request.get(...)`) und mit `pypdf` den Text auslesen (`AdminListPage.list_text`).
Ein Name steht nicht nur in den Abo-Zeilen, sondern evtl. auch im Depot-Kopf als Kontaktperson
(`Kontakt: Boro Sadler` in den Testdaten). Für "Abo erscheint (nicht)" nur Zeilen ohne `Kontakt:` prüfen.

# Juntagrico 2.0 Upgrade (von 1.7)

Erkenntnisse aus der Migration der E2E-Tests von Juntagrico 1.7.x auf 2.0.7.

## Signup-/Subscription-Wizard: alle URLs umbenannt

Der komplette Anmelde-/Abo-Flow wurde in 2.0 unter `/subscription/create/` neu strukturiert. Die `wait_for_url`-Aufrufe in `conftest.py` (`member_context`) und `pages/wizard_page.py` mussten angepasst werden:

| Schritt | 1.7 | 2.0 |
|---|---|---|
| Abo-Teile | `/my/create/subscription/` | `/subscription/create/parts/` |
| (neu) Extras | – | `/subscription/create/extras/` |
| Depot | `/selectdepot/` | `/subscription/create/depot/` |
| Startdatum | `/start/` | `/subscription/create/start/` |
| Co-Member | `/addmembers/` | `/subscription/create/comembers/` |
| Anteilscheine | `/shares/` | `/subscription/create/shares/` |
| Zusammenfassung | `/summary/` | `/subscription/create/summary/` |
| Welcome | `/my/welcome` | `/signup/welcome` |
| Abbrechen | `/my/create/subscription/cancel/` | `/subscription/create/cancel/` |

Die Signup-Einstiegs-URL `/my/signup/` existiert in 2.0 als Backwards-Compat-Alias weiter (kanonisch ist `/signup/`).

## Wizard-Flow ist dynamisch (`signup_manager.get_next_page()`)

Welche Schritte erscheinen, entscheidet `get_next_page()` zur Laufzeit. Der **Extras-Schritt** erscheint nur, wenn ein Extra-Abo existiert (`SubscriptionType.objects.is_extra().visible().exists()`). Die `generate_testdata` legt **kein** Extra-Abo an → der Extras-Schritt wird übersprungen. Bei eigener Testdaten-Anpassung muss der Wizard-Pfad ggf. adaptiv (URL prüfen statt feste Sequenz) navigieren.

## Co-Member-Seite: kein "Überspringen"-Link mehr

In 2.0 (`add_member.html`) gibt es keinen `Überspringen`-Link. Ohne Co-Member weiterzukommen erfolgt über den `?next`-Link. Robust per href ansprechen, nicht per Text (übersetzungsabhängig):

```python
page.locator("a[href='?next']").first.click()
```

## Projekt-Template-Overrides: Pfade haben sich geändert

Custom-Templates wurden in 2.0 verschoben/umbenannt. Ein Projekt-Override am alten Pfad wird **stillschweigend nicht mehr verwendet** (kein Fehler, der Custom-Inhalt verschwindet einfach):

| Zweck | 1.7-Template | 2.0-Template |
|---|---|---|
| Signup-Formular | `signup.html` | `juntagrico/signup/member.html` |
| Startdatum | `createsubscription/select_start_date.html` | `juntagrico/subscription/create/select_start_date.html` |

Die Block-Struktur ist identisch geblieben — Override 1:1 auf den neuen Pfad verschieben.

## Submit-Buttons über `#submit-id-submit` ansprechen, nicht über das Label

juntagrico/crispy-forms rendert den Submit-Button mit der stabilen id `submit-id-submit`.
Das Button-**Label** ist dagegen nicht stabil: In 2.0.8 wurde der Submit-Button des
Signup-Personendaten-Formulars (`/my/signup/`) von "Anmelden" auf "Weiter" umbenannt — ein
reiner Patch-Release, der über ein loses Pinning (`~=2.0.7`) stillschweigend hereinkam und
`get_by_role("button", name="Anmelden")` in den Timeout laufen liess.

**Fix:** Auf Wizard-/Crispy-Formularen per id ansprechen:

```python
page.locator("#submit-id-submit").click()
```

(Die Login-Seite `/accounts/login/` ist kein Crispy-Form und heisst weiterhin "Anmelden".)

## Mail-Form: `/my/mails` → `/email/write/`, neue Empfänger-Logik

Die Mail-Versand-Seite ist von `/my/mails` auf `/email/write/` umgezogen (Crispy-Form `juntagrico/email/write.html`). Das frühere "Einzeladresse senden" (`#allsingleemail`/`#singleemail`) gibt es nicht mehr — Empfänger sind jetzt Mitglieder/Tätigkeitsbereiche/Einsätze/Depots (select2) bzw. Listen (`to_list`-Checkboxen: `all_subscriptions`, `all_shares`) oder eine **Kopie an sich selbst** (`copy`-Checkbox). Für einen Test-Mailversand an den Admin ist `copy` am robustesten (Admin = Absender = Empfänger).

Weitere Stolpersteine:
- **Editor:** djrichtextfield nutzt weiterhin **TinyMCE** (`init_template: tinymce.js`), `tinymce.activeEditor.setContent(...)` + `tinymce.triggerSave()` funktionieren weiter. Aber: TinyMCE lädt **nur, wenn `DJRICHTEXTFIELD_CONFIG = richtextfield_config(LANGUAGE_CODE)` in `settings.py` gesetzt ist** (`from juntagrico.defaults import richtextfield_config`). Fehlt das, lädt das lokale `tinymce.min.js` nicht und der Editor initialisiert nie — `wait_for_function` auf `tinymce` läuft in den Timeout.
- **Submit-Button:** Label wird per AJAX (`emailForm.js`) durch die Empfängerzahl ersetzt → per `#submit-id-submit` ansprechen, nicht per `name="Senden"`.
- **Erfolg:** redirect auf `/email/sent` (kein `/result/<n>/` mehr) → Erfolg über die Ziel-URL prüfen.

## Depot-Listen-Form: `/manage/list` → `/list`

Die Depot-Listen-Seite ist auf `/list` umgezogen (`name='lists'`); `/manage/list` liefert **404**. Das Datumsfeld `input[name='for_date']` (`GenerateListForm`) und der Button "Listen Erzeugen" existieren weiter.

Zwei Fallstricke nach erfolgreichem Submit (POST → 302):
- juntagrico macht `HttpResponseRedirect('')` (leerer Location-Header). Chromium **folgt dem nicht** → leere Seite. Nach dem Submit explizit `goto("/list")`, um Ergebnis/Meldungen zu sehen.
- Die Erfolgsmeldung lautet `Listen erfolgreich erstellt.` (nicht "Listen erstellt") und ist transient. Robuster: Erfolg über die generierten Download-Links (`a[href*='/list/']`) im `depot_lists`-Block prüfen, nicht über `.alert-success`.

## EmailAuditMiddleware muss an neue Mail-URLs/Felder angepasst werden

Der gartenberg-eigene `EmailAuditMiddleware` (`gartenberg/middleware.py`) hängt an den Mail-Versand-POSTs. In 2.0 änderten sich URLs (`/email/write/`, `/email/{to,depot,area,job}/<id>/`) **und** Feldnamen (`from_email` statt `sender`; Empfänger via `to_list`/`to_members`/`to_areas`/`to_jobs`/`to_depots`/`copy` statt `all*`/`recipients`). Echte Sends erkennt man am Submit-Feld `submit` im POST (Vorbefüll-POSTs mit `members` haben das nicht).

**Regressions-Erkennung — zwei Ebenen nötig:** Die Unit-Tests (`gartenberg/tests/test_email_audit.py`) prüfen die Middleware-Logik isoliert gegen **hartkodierte** POST-Daten — sie fangen Code-Fehler, aber **nicht** ein erneutes stilles Ändern der juntagrico-Mailform. Dafür braucht es den **Integrationscheck** in `tests/test_admin_mail.py`: nach dem realen Versand das EmailAuditLog-Admin-Changelist (`/admin/gartenberg/emailauditlog/`) öffnen und den Betreff verifizieren (echtes Formular → Middleware → Log).

## Form-Submit + sofortiges `goto()` → Timeout auf "load"

Ein Submit per `click()` wartet **nicht** auf die ausgelöste Navigation (POST → 302 → GET). Ruft der Test
direkt danach `page.goto(...)` auf (z. B. zum "Neuladen" derselben Seite), kollidieren die beiden
Navigationen: Server-seitig sind beide GETs mit 200 beantwortet, aber das `load`-Event des `goto()` kommt
nie → `Page.goto: Timeout 30000ms exceeded` (flaky, z. B. `test_order_additional_share`).

**Fix:** Den Klick in `expect_navigation()` wickeln, damit die Submit-Navigation abgeschlossen ist:

```python
with page.expect_navigation():
    page.get_by_role("button", name="Bestellen").click()
page.wait_for_load_state("networkidle")
```

## juntagrico 2.1: neue Signup-, Kündigungs- und Bereichs-Mechanik

- **Signup-Schritt "Mitglied werden"** (`/subscription/create/membership/`) zwischen Co-Members und
  Anteilscheinen. Checkbox `input[name='membership']` ist wie `agb` versteckt → `check(force=True)`, dann
  `#submit-id-submit`. Danach zeigt das Profil "Du hast die Mitgliedschaft beantragt." (nicht "aktiv").
- **`/my/cancel/membership` gibt 404.** Neu ist die gemeinsame Seite `/my/cancellation`. Vorauswahl des
  Radio `account` ist "Mitglied nach der Kündigung löschen" → in Tests immer `account=True` wählen, sonst
  löscht ein erfolgreicher Submit das geteilte E2E-Mitglied. Abo behalten: `primary_subscription_<id>=keep`.
  Die Zahlungsangaben (IBAN, Adresse) blendet die Seite per JS aus, sobald nichts zurückzuzahlen ist
  (z.B. 0 Anteilscheine gekündigt). Das IBAN-Feld nur füllen, wenn es sichtbar ist (`is_visible()`), sonst
  läuft `fill` je nach Timing in den 30-s-Timeout ("element is not visible").
- **Tätigkeitsbereich beitreten/verlassen nur noch per POST** (`@require_POST`, CSRF). `goto(".../join")`
  gibt 405 und ändert nichts. Über das Label `label[for='area<id>']` klicken (das Input des CSS-Switches
  liegt ausserhalb des Klickbereichs; `check(force=True)` meldet "did not change its state") und mit
  `expect_response("**/join")` auf den AJAX-POST warten.
- **JS-Helfer `timed_text_class_change`** hat neu die Signatur `(button, dt, node, text, class)` und wird in
  `action` aufgerufen. Eine eigene DataTables-Schaltfläche mit der alten Signatur wirft beim Init, worauf
  die **ganze** Button-Leiste (auch die juntagrico-Buttons) fehlt.

---

## `wait_for_url("**/")` trifft auch die Login-Seite

Das Muster passt auf jede Adresse mit Schrägstrich am Ende, also auch auf `/accounts/login/`. Eine gescheiterte oder noch
laufende Anmeldung bleibt so unbemerkt; erst der nächste Test landet auf der Login-Seite.

**Fix:** Darauf warten, dass die Login-Seite verlassen ist:

```python
page.wait_for_url(lambda url: "/accounts/login/" not in url)
```

---

## Diagramme: gezeichnetes Ergebnis prüfen, nicht die Optionen

Chart.js ignoriert unbekannte Optionen stillschweigend; die Seite lädt fehlerfrei und zeichnet trotzdem falsch. Deshalb
über `Chart.getChart(canvas)` Achsen, Lage der Punkte und Segmente auslesen (`e2e/pages/admin_key_figures_page.py`).
