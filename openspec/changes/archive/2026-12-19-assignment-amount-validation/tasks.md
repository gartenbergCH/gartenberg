# Tasks

## 1. Formular mit Wertebereich

- [x] 1.1 `AssignmentAmountForm` (ModelForm für `Assignment`, `fields = '__all__'`) in einem neuen Modul
  `gartenberg/assignment_admin.py` anlegen: `clean_amount` prüft `0 < amount <= 10` nur bei neuer Instanz oder wenn
  `amount` in `changed_data` ist. Die Fehlermeldung nennt den Bereich. Das Widget bekommt `min="0"`, `max="10"`,
  `step="any"`. Grenzen als Modulkonstanten. Prüfen mit Unit-Tests in `gartenberg/tests/test_assignment_amount.py`:
  2, 0.5 und 10 gültig; -2, 0, 10.5 und 11 ungültig; eine bestehende Zuweisung mit unverändertem Wert 0 oder -2 ist
  gültig; die Änderung von -2 auf 2 ist gültig (`tooling/docker.sh test`).

## 2. Einhängen in die juntagrico-Admins

- [x] 2.1 `gartenberg/apps.py` mit `GartenbergConfig` (`name = 'gartenberg'`, `default_auto_field` wie in den Settings)
  anlegen. In `ready()` setzt sie über `admin.site.get_model_admin` das Formular am `Assignment`-Admin und ersetzt in
  den Inlines von `RecuringJob` und `OneTimeJob` die `AssignmentInline`-Klassen durch eine Unterklasse mit
  `form = AssignmentAmountForm`. Fehlt ein erwarteter Admin oder das Inline, bricht der Start mit einer Exception ab.
  Prüfen: `tooling/docker.sh manage makemigrations --check --dry-run` meldet keine Änderungen, und
  `tooling/docker.sh manage check` läuft fehlerfrei.
- [x] 2.2 Admin-Integrationstests (Django-`Client`, Superuser, POST auf die Admin-Changeforms) in
  `gartenberg/tests/test_assignment_amount.py` ergänzen. Prüfen per `tooling/docker.sh test`:
  - Inline am Job mit Wert -2: kein Speichern, Fehler am Feld.
  - Inline am EinzelJob mit Wert 0: kein Speichern.
  - Maske «Einsätze» mit Wert 15: kein Speichern.
  - Maske «Einsätze» mit Wert 2: wird gespeichert.
  - Abgesagter Job mit bestehenden Zuweisungen mit Wert 0 lässt sich mit geänderter Beschreibung speichern, die
    Werte bleiben 0.
  - Das Absagen eines Jobs setzt die Werte weiterhin ohne Fehler auf 0.
  - Ein Koordinator mit `can_modify_assignments` erhält die Fehlermeldung ebenfalls (Inline am Job).
- [x] 2.3 Test, dass alle drei registrierten Admins `AssignmentAmountForm` verwenden (Formular des
  `Assignment`-Admins, Formular des Assignment-Inlines von `RecuringJob` und `OneTimeJob`). Er schützt vor stillen
  Regressionen bei juntagrico-Upgrades. Prüfen per `tooling/docker.sh test`.

## 3. E2E und Dokumentation

- [x] 3.1 Playwright-E2E-Test (vorher `docs/e2e-reference.md` lesen, Submit über `#submit-id-submit` bzw. den
  Admin-Speichern-Button per Name/ID): Im Admin am Job eine Zuweisung mit Wert -2 erfassen, speichern, und die
  Fehlermeldung in der Inline-Zeile prüfen. Dann den Wert auf 2 korrigieren und erfolgreich speichern. Screenshots
  beim Fehler und nach erfolgreichem Speichern. Prüfen per `tooling/docker.sh e2e`. Die Laufzeit der Suite darf die
  bisherige Baseline nicht deutlich überschreiten.
- [x] 3.2 Den neuen Testfall in `docs/e2e-testcases.md` im passenden Funktionsblock eintragen. Prüfen: Der Eintrag
  existiert und verweist auf den Test.
- [x] 3.3 `tooling/docker.sh lint` läuft ohne Befunde.

## Workflow follow-up

- Nach dem Deploy #5503 im Admin von -2 auf 2 korrigieren (manuell, nicht Teil des Codes).
- Change nach Review archivieren (`/openspec-archive-change`).
