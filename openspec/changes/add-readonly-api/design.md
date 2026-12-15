# Design

## Context

GartenBerg ist eine Django-5.2-Anwendung (juntagrico 2.1.2) ohne bestehende API. Betroffene Modelle: `juntagrico.Share` (`paid_date`, `cancelled_date`, `termination_date`, `payback_date`), `juntagrico.Subscription` (`activation_date`, `cancellation_date`, `deactivation_date`, aus `SimpleStateModel`), `juntagrico_billing.Bill` (`paid`, `amount` als `FloatField`). Eigene URLs hängen in `gartenberg/urls.py` vor dem juntagrico-Catch-all. Das Projekt pinnt Abhängigkeiten exakt (`==`), damit Dependabot über die CI gated.

## Goals / Non-Goals

**Goals:**
- Kleine, schreibgeschützte JSON-API mit automatisch erzeugter OpenAPI-Spezifikation.
- Token ohne manuelle Einrichtung, auch auf Testsystemen und im Demo-Stack.

**Non-Goals:**
- Schreibzugriffe, Listen/Suche, mehrere Tokens, Rollen, Token-Rotation per API, Rate-Limiting.

## Decisions

- **django-ninja** für Endpunkte und OpenAPI: erzeugt das Schema aus Typannotationen, unterstützt `HttpBearer` und passt zu Django 5.2. Alternative DRF + drf-spectacular – verworfen (mehr Abhängigkeiten und Konfiguration für drei Endpunkte). Alternative handgeschriebenes Schema – verworfen (Drift-Gefahr). Aktuelle Version und Django-Kompatibilität beim Umsetzen per Doku prüfen und exakt pinnen.
- **Token-Speicherung**: Modell `ApiToken` (ein Datensatz) in der App `gartenberg` mit Migration. Das Token wird im Klartext gespeichert, weil es für Administrierende einsehbar sein muss (festes, geteiltes Token). Erzeugung mit `secrets.token_urlsafe(32)`. Alternative Hash + Anzeige nur einmalig – verworfen, da "festes Token" gewünscht und sonst bei Verlust Neuerzeugung nötig wäre.
- **Erzeugung beim Start**: in `AppConfig.ready()` ist DB-Zugriff unsauber (Migrationen, Tests). Stattdessen `post_migrate`-Signal, das das Token anlegt, falls keines existiert. Läuft bei jedem `migrate` (im Container-Start der Fall); idempotent. Annahme: die Produktions-Startsequenz führt `migrate` aus; beim Umsetzen im Dockerfile/Entrypoint verifizieren.
- **Anzeige**: schreibgeschützt im Django-Admin (nur Superuser, nicht löschbar/anlegbar/änderbar). Kein Logging des Tokens.
- **Token-Vergleich** mit `secrets.compare_digest`.
- **Pfade**: `/api/shares/{id}`, `/api/subscriptions/{id}`, `/api/bills/{id}`, Schema unter `/api/openapi.json`, ohne Auth. Die interaktive Docs-UI von ninja wird deaktiviert (reduziert Angriffsfläche und vermeidet CDN-Assets, die zur CSP/Security-Header-Konfiguration passen müssten).
- **Antworten**: Datumsfelder als ISO-Datum oder `null`; `amount` als Zahl (float) wie im Quellmodell. Nur die geforderten Felder plus `id`, keine Namen oder Mitgliederbezüge.
- **Unbekannte Id → 404**, ungültige Id (nicht numerisch) → 422 durch ninja.

## Risks / Trade-offs

- Klartext-Token in der DB → Zugriff nur über Admin (Superuser) und DB; Token ist nur lesend wirksam. Rotation: Datensatz löschen und `migrate` bzw. Neustart.
- Statische Existenz-Abfrage über Ids erlaubt Enumeration, aber nur mit Token → akzeptiert.
- Neue Abhängigkeit → gepinnt, CI-gated.
- Security-Header-Tests (`test_security_headers`) und Axes dürfen von der API nicht gestört werden → Test ergänzen, dass `/api/` ohne Session funktioniert.
- `Bill.amount` ist Float → Rundungsartefakte möglich; wird unverändert weitergegeben (Dokumentation in OpenAPI-Beschreibung).

## Open Questions

- Soll das Token zusätzlich per Umgebungsvariable vorgegeben werden können (für reproduzierbare Testsysteme)? Annahme: nein, vorerst nicht.
