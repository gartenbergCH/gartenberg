# Tasks

## 1. Abhängigkeit und Grundgerüst

- [x] 1.1 django-ninja-Version und Django-5.2-Kompatibilität per Doku prüfen, exakt in `requirements.txt` pinnen, `tooling/docker.sh install`
- [x] 1.2 `ninja` ist keine Django-App-Pflicht; API-Modul `gartenberg/api.py` anlegen, Router in `gartenberg/urls.py` unter `api/` vor dem juntagrico-Catch-all einhängen, Docs-UI deaktivieren, Schema unter `/api/openapi.json`

## 2. Token (api-access)

- [x] 2.1 Modell `ApiToken` + Migration
- [x] 2.2 `post_migrate`-Handler legt das Token idempotent an (`secrets.token_urlsafe`)
- [x] 2.3 Schreibgeschützte Admin-Anzeige (nur Superuser, kein Add/Change/Delete)
- [x] 2.4 `HttpBearer`-Authentifizierung mit `compare_digest`; OpenAPI-Endpunkt bleibt ohne Auth
- [x] 2.5 Prüfen, dass der Start (Dockerfile/Entrypoint, Testsystem) `migrate` ausführt

## 3. Endpunkte

- [x] 3.1 `GET /api/shares/{id}` (paid_date, cancelled_date, termination_date, payback_date)
- [x] 3.2 `GET /api/subscriptions/{id}` (activation_date, cancellation_date, deactivation_date)
- [x] 3.3 `GET /api/bills/{id}` (paid, amount)
- [x] 3.4 Beschreibungen, Fehlerantworten (401/404) und Bearer-Schema im OpenAPI-Dokument

## 4. Tests

- [x] 4.1 Django-Tests: 401 ohne/mit falschem Token, 200 mit Token, 404 unbekannte Id, null-Daten, alle Daten gesetzt (je Endpunkt)
- [x] 4.2 Django-Tests: Token wird einmalig angelegt und bleibt bei erneutem `post_migrate` gleich
- [x] 4.3 Test: OpenAPI ohne Token abrufbar, enthält die drei Pfade und das Bearer-Schema
- [x] 4.4 Test: Admin zeigt Token nur Superusern, nicht änderbar
- [x] 4.5 `tooling/docker.sh test` und `lint` grün; E2E-Suite-Laufzeit unverändert prüfen

## 5. Doku

- [x] 5.1 README: Token auslesen, Beispielaufruf mit `curl`, Endpunkte, Rotation
- [x] 5.2 Sonar/Trivy-Pipeline prüfen (neue Abhängigkeit)
