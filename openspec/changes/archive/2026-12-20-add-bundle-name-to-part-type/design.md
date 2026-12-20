# Design

## Context

Siehe proposal.md. `PartTypeOut` in `gartenberg/api.py` löst `category` über `obj.bundle.category` auf; `SubscriptionPartType.bundle` ist der Fremdschlüssel auf `SubscriptionBundle`, dessen Anzeigename das Feld `long_name` ist (ein Feld `name` gibt es nicht; `__str__` = «Kategorie - long_name», in Juntagrico als «(Nicht Bestellbar) - Einsatz nachholen» sichtbar). Der Typ-Fremdschlüssel `bundle` ist in juntagrico Pflicht, `""` tritt also nur bei einem leeren `long_name` auf.

## Goals / Non-Goals

**Goals:**
- Dem Dashboard den Paketnamen je Bestandteil-Typ liefern und danach filtern lassen.

**Non-Goals:**
- Keine Paket-Id, Paketbeschreibung oder Pakete als eigene Ressource.
- Keine Änderung von `type.name` oder `part_type_name_contains`.

## Decisions

- **Quelle `bundle.long_name`.** Es ist der einzige Name des Pakets und entspricht dem «Einsatz nachholen» der Anforderung. Alternative `str(bundle)` verworfen: enthält die Kategorie («(Nicht Bestellbar) - …») und ist damit instabil.
- **Eigener Filter statt Erweiterung von `part_type_name_contains`.** Wie in der Anforderung bevorzugt: bestehende Aufrufer («probe») behalten ihr Verhalten. Umsetzung als `Q(pk__in=SubscriptionPart.objects.filter(type__bundle__long_name__icontains=…).values('subscription'))`, analog zum bestehenden Filter, damit ein Abo mit mehreren passenden Bestandteilen nur einmal erscheint.
- **Feld direkt am `type`-Objekt** (gleiche Auflösung wie `category`), damit alle drei Endpunkte es ohne weiteren Code liefern.

## Risks / Trade-offs

- [Paketname ist frei editierbar und kann umbenannt werden] → wie beim Typnamen; das Dashboard sucht per Teilstring, `type.id` bleibt der stabile Schlüssel.
- [Zusätzliche Abfrage je Bestandteil] → `parts__type__bundle` ist bereits für `category` geladen; Prefetch-Pfade prüfen und per Test mit `assertNumQueries` absichern, falls bestehende Tests das tun.
