# Design

## Context

`/manage/subscription` ist juntagricos `SubscriptionView` (`manage-subscription`, Permissions `view_subscription`, `change_subscription`, `can_filter_subscriptions`; Queryset `Subscription.objects.active().prefetch_for_list`). Das Template `juntagrico/manage/subscription/show.html` lässt sich über `gartenberg/templates/` überschreiben. GartenBerg-eigene Seiten (z. B. `einsatzliste/`) hängen in `gartenberg/urls.py` vor dem juntagrico-Catch-all. juntagrico selbst bietet keinen Export für diese Liste.

## Goals / Non-Goals

**Goals:**
- Export mit denselben Daten und derselben Berechtigung wie die Seite.
- Keine Änderung an juntagrico, keine neue Abhängigkeit (django-import-export ist als juntagrico-Abhängigkeit bereits installiert).

**Non-Goals:**
- Berücksichtigung der Browser-Filter der Tabelle.
- Export anderer Listen (ausstehende, Probe-Abos usw.), .xlsx-Format.

## Decisions

- **Eigene View `subscription_export` unter `manage/subscription/export`**, vor dem juntagrico-Include. Gleiche Permission-Liste wie `SubscriptionView` (`MultiplePermissionsRequiredMixin` bzw. Decorator aus `juntagrico.view_decorators`; exakte Form beim Umsetzen aus `.reference-src` übernehmen). Alternative: `SubscriptionView` unterklassieren und `get` abfangen – verworfen, weil die URL von juntagrico nicht überschrieben werden müsste und eine eigene URL klarer testbar ist.
- **Queryset wiederverwenden** (`Subscription.objects.active()` mit Prefetch), damit "aktiv" immer identisch zur Seite bleibt. Pro Abo eine Zeile mit `subscription.primary_member` (`None` ergibt leere Namensfelder); beim Umsetzen prüfen, ob `prefetch_for_list` den Hauptbezüger bereits lädt, sonst `select_related('primary_member')`.
- **Export über `import_export.resources.Resource`** (`SubscriptionExportResource`) mit dem CSV-Format von import-export; `delimiter=';'` wird an tablib durchgereicht, das BOM (`utf-8-sig`-Verhalten) wird vorangestellt. Die juntagrico-`SubscriptionResource` wird nicht wiederverwendet (Admin-Export, andere Spalten, alle Abos).
- **CSV statt .xlsx**: Alternative `openpyxl` – verworfen (neue Abhängigkeit für gleichen Nutzen).
- **Spaltenname `Deptname`** wird wörtlich wie gewünscht übernommen; Inhalt über `content_strings()` mit "; " verbunden.
- **CSV-Injection**: `IMPORT_EXPORT_ESCAPE_FORMULAE_ON_EXPORT` entfernt nur ein führendes `=` und genügt nicht; deshalb eigenes Escaping in den `dehydrate_*`-Methoden. Zellen, die mit `= + - @` (bzw. Tab/CR) beginnen, erhalten ein vorangestelltes `'`.
- **Button** per Template-Override von `show.html` (`{% extends %}` des Originals, Ergänzung im Block `content`), damit nur der Button hinzukommt und juntagrico-Updates die Tabelle weiter liefern.

## Risks / Trade-offs

- Template-Override koppelt an Blocknamen von juntagrico → beim Versions-Bump per `ref-src` prüfen; E2E-Test fängt einen verschwundenen Button.
- Personenbezogene Daten verlassen das System als Datei → Berechtigung identisch zur Seite, sonst keine Ausweitung (Name/Depot sind dort bereits sichtbar).
- Weitere Mitglieder eines Abos fehlen im Export → bewusst so gewünscht, in der Doku vermerken.
