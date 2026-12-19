# Design

## Context

- `Assignment.amount` ist in juntagrico 2.1.2 ein `FloatField` ohne Validatoren (`entity/jobs.py:650`).
- Es gibt drei Admin-Einstiegspunkte, die juntagrico in `juntagrico/admin.py` registriert:
  - `AssignmentAdmin` für `Assignment`,
  - `JobAdmin` für `RecuringJob`, mit `inlines = [ContactInlineForJob, AssignmentInline]`,
  - `OneTimeJobAdmin` für `OneTimeJob`, mit `inlines = [ContactInlineForJob, AssignmentInline, JobExtraInlineForOnetimeJob]`.
- `AssignmentInline` und `AssignmentAdmin` setzen kein eigenes `form`. Sie verwenden das generierte ModelForm.
- juntagrico-assignment-request patcht `JobAdmin.get_queryset` auf Klassenebene, ersetzt die Admins aber nicht.
- Beim Absagen setzt `lifecycle/job.py` per `assignment_set.update(amount=0)` alle Werte auf 0. Das geschieht im
  `pre_save` des Jobs und umgeht damit jede Formularvalidierung.
- `gartenberg` steht in `INSTALLED_APPS` **vor** `juntagrico`. Deshalb läuft `gartenberg/admin.py` beim Autodiscover,
  bevor juntagrico seine Admins registriert. Ein `unregister` oder eine Anpassung dort findet die Admins noch nicht.
  `JuntagricoAdminConfig` steht ganz vorne, und ihr `ready()` (Autodiscover) läuft vor dem `ready()` aller anderen Apps.
- Django 5.2: Es gibt die öffentliche API `admin.site.get_model_admin(model)`.

## Goals / Non-Goals

**Goals:**
- Eine einzige Formularklasse mit der Regel. Sie wird in allen drei Masken verwendet.
- Die übrigen Eigenschaften der registrierten juntagrico-Admins bleiben vollständig erhalten (Koordinator-Mixins,
  Rechte, `raw_id_fields`, `get_extra`/`get_max_num`, der Patch von assignment-request).

**Non-Goals:**
- Kein Constraint und kein Validator auf Modell- oder DB-Ebene. Das bräuchte einen Patch an juntagrico oder eine
  Migration auf einem fremden Modell, und es würde das Absagen (Wert 0) brechen.
- Keine Prüfung im Formular von juntagrico-assignment-request.
- Keine Bereinigung bestehender Daten.

## Decisions

### 1. Eigenes ModelForm `AssignmentAmountForm` mit Prüfung in `clean_amount`
Das Formular prüft `0 < amount <= 10`, aber nur wenn `'amount' in self.changed_data` oder die Instanz neu ist
(`self.instance._state.adding`). Die Grenzen stehen als Konstanten im Modul (`MIN_EXCLUSIVE = 0`, `MAX = 10`).
- *Warum nicht `MinValueValidator`/`MaxValueValidator` am Formfeld?* Die Prüfung soll bei unveränderten Altwerten
  (0 bei abgesagten Jobs, -2 bei #5503) nicht anschlagen. Bestehende Inline-Zeilen werden in Django-Formsets immer
  validiert, auch wenn sie unverändert sind. Feldvalidatoren laufen ohne Bedingung. `clean_amount` kann
  `changed_data` berücksichtigen.
- Ausserdem: `MinValueValidator(0)` würde 0 erlauben. Für «grösser als 0» wäre ein eigener Validator nötig.
- Zusätzlich bekommt das Widget `min`/`max`/`step="any"` als Hinweis im Browser. Massgebend ist die Prüfung auf dem
  Server.
- Fehlermeldung (Deutsch, mit `gettext`): «Der Wert muss grösser als 0 und höchstens 10 sein.»

### 2. Einhängen per `AppConfig.ready()` in `gartenberg/apps.py`, mit den registrierten Admin-Instanzen
In `ready()` holt der Code die Instanzen mit `admin.site.get_model_admin(...)` und passt sie an:
- `Assignment`: am Admin `form = AssignmentAmountForm` setzen.
- `RecuringJob` und `OneTimeJob`: in `inlines` jede Klasse, die von `AssignmentInline` erbt, durch eine Unterklasse
  mit `form = AssignmentAmountForm` ersetzen. Die Unterklasse wird pro Fund dynamisch von der registrierten Klasse
  abgeleitet, damit allfällige Anpassungen einer Unterklasse von `AssignmentInline` erhalten bleiben.

`ready()` läuft nach dem Autodiscover, weil `JuntagricoAdminConfig` in `INSTALLED_APPS` zuerst steht. Die Anpassung
wirkt auf die Instanz, nicht auf die juntagrico-Klasse. Sie ist nachgelagert und kommt ohne `unregister`/`register` aus.
Wenn ein erwarteter Admin oder das Inline fehlt (z. B. nach einem juntagrico-Upgrade), bricht der Start mit einer
klaren Exception ab. Der Schutz soll nicht still verloren gehen.

Betrachtete Alternativen:
- *Unregister und Re-Register mit Unterklassen der juntagrico-Admins.* Das ist sauber, aber es gibt drei
  Unterklassen und Imports aus `juntagrico.admins.*`. Die Unterklasse müsste zudem genau von der registrierten Klasse
  erben, sonst gingen fremde Anpassungen verloren. Mehr Code für dasselbe Ergebnis.
- *Klassenattribut `AssignmentInline.form` setzen (Monkeypatch).* Am wenigsten Code, aber es ändert die
  juntagrico-Klasse global. Das widerspricht der Regel «Override statt Patch» in AGENTS.md.
- *In `gartenberg/admin.py`.* Funktioniert nicht, weil die Datei vor `juntagrico/admin.py` geladen wird (siehe
  Context).
- *`pre_save`-Signal mit Exception.* Das ergäbe im Admin einen 500er statt einer Feldmeldung und würde das Absagen und
  die Selbstanmeldung mitprüfen.

### 3. `gartenberg/apps.py` neu
Es gibt noch keine AppConfig. Eine einzelne `AppConfig`-Unterklasse in `apps.py` wird von Django automatisch
verwendet. `INSTALLED_APPS` bleibt unverändert. `default_auto_field` muss dem bisherigen Verhalten entsprechen
(Projekt-Setting), damit keine Migration entsteht. Das prüft `makemigrations --check`.

## Risks / Trade-offs

- [juntagrico ändert bei einem Upgrade Admin-Klassen oder Inlines] → Der Start schlägt mit einer Exception fehl.
  Zusätzlich prüft ein Test, dass alle drei Masken das Formular verwenden.
- [Neue AppConfig verändert `default_auto_field` und erzeugt Migrationen] → `makemigrations --check` als Task.
- [Grenze 10 ist zu tief für einen künftigen Spezialfall] → Konstante im Code, leicht anpassbar.
- [Unveränderte ungültige Altwerte bleiben bestehen] → Gewollt. #5503 wird von Hand korrigiert.
- [Zuweisung, die beim Absagen im selben Speichervorgang geändert wird] → Der geänderte Wert wird geprüft, und der
  Job-`pre_save` setzt danach ohnehin alle auf 0. Daran ändert sich nichts.

## Migration Plan

Reiner Code-Deploy, keine DB-Migration. Zum Rollback reicht ein Revert des Commits.
