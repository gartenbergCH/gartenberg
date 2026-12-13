# Tasks

## 1. Export-View

- [x] 1.1 `.reference-src/juntagrico` `SubscriptionView` und `Subscription.primary_member`/`content_strings` lesen und die Permission-Absicherung festlegen; verifizieren, dass die Notiz in design.md stimmt
- [x] 1.2 View `subscription_export` in `gartenberg/views.py` implementieren (CSV, `;`, UTF-8 BOM, Spalten, Zeile pro Abo mit Hauptbezüger, Injection-Schutz, Dateiname `abos-YYYY-MM-DD.csv`) und Route `manage/subscription/export` in `gartenberg/urls.py` vor dem Catch-all eintragen
- [x] 1.3 Django-Tests in `gartenberg/tests/test_subscription_export.py` (Kopfzeile, Werte, Abo mit weiterem Mitglied ergibt genau eine Zeile, Abo ohne Hauptbezüger, nur aktive Abos, Formel-Entschärfung, 403 ohne Recht, Redirect ohne Login); Verifikation mit `tooling/docker.sh test`

## 2. Button auf der Übersicht

- [x] 2.1 Template-Override `gartenberg/templates/juntagrico/manage/subscription/show.html` mit Export-Button; verifizieren durch Aufruf von `tooling/docker.sh demo` bzw. Test, dass der Button auf der Seite erscheint
- [x] 2.2 E2E-Test mit Screenshots (Button sichtbar, Download-Inhalt), vorher `docs/e2e-reference.md` lesen; `docs/e2e-testcases.md` ergänzen; verifizieren mit `tooling/docker.sh e2e` (Laufzeit im Rahmen der Baseline)

## 3. Abschluss

- [x] 3.1 README bzw. Admin-Doku um den Export ergänzen (inkl. Hinweis "eine Zeile pro Abo, nur Hauptbezüger") und verifizieren, dass `tooling/docker.sh test` und `ruff` grün sind
