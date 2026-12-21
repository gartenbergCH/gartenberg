# Design

## Context

Siehe proposal.md. `list_subscriptions` in `gartenberg/api.py` verknüpft Filter über `_filtered` mit UND; Bestandteil-bezogene Filter werden als `Q(pk__in=SubscriptionPart.objects.filter(…).values('subscription'))` formuliert, damit ein Abo mit mehreren passenden Bestandteilen nur einmal erscheint. `parts` ist am Abo (`related_name='parts'`) bereits vorgeladen und enthält alle Bestandteile ungefiltert. `PartOut` hat heute kein `id`.

## Goals / Non-Goals

**Goals:**
- Offene Aboänderungen serverseitig und in einem Aufruf (mit Paginierung) ermitteln lassen.
- Bestandteile eindeutig adressierbar machen.

**Non-Goals:**
- Kein Filter nach Kategorie oder «probe» am Bestandteil.
- Keine Erkennung, ob die Änderung «abgeschlossen» ist oder zu einem bestimmten Prozess gehört; das bleibt Sache des Dashboards.
- Keine Schreibzugriffe.

## Decisions

- **Benannter Filter statt zwei generischer.** Der Abnehmer bietet beides an. Die zwei generischen Filter (`part_cancelled_open`, `part_dates_empty`) wären auf Abo-Ebene je ein EXISTS und damit UND-verknüpft exakt gleichwertig, aber die Definition «offene Änderung» läge dann verteilt im Dashboard, und jede Verfeinerung (z. B. Kategorie) bräuchte eine Abstimmung über zwei Filter, die am selben Bestandteil ausgewertet werden müssten. Der benannte Filter hält die Definition an einer Stelle, ist mit einem Test pro Bedingung abgesichert und spiegelt die Dashboard-Definition (UC-021) eins zu eins. Gegenargument (fachliche Logik in einer generischen API) wiegt wenig, weil die Definition ausschliesslich aus Rohdaten des Abos besteht. Alternative verworfen: generische Filter.
- **Umsetzung** mit zwei Unterabfragen auf `SubscriptionPart` (je `values('subscription')`) und `cancellation_date__isnull=True` auf dem Abo:
  - wegfallend: `cancellation_date__isnull=False, deactivation_date__isnull=True`
  - neu: `activation_date`, `cancellation_date`, `deactivation_date` alle `isnull=True`
  Alle drei Bedingungen mit UND; nur `true` ist erlaubt, damit der Parameter keinen undefinierten Sinn bekommt.
- **`open_part_change=false` → 422.** Ein Boolean, der nur einen Wert kennt, ist in dieser API sonst nicht üblich (`paid`, `published` kennen beide). Alternative: `false` = «alle Abos ohne offene Änderung». Verworfen, weil das fast den ganzen Bestand lieferte und die Anforderung es nicht verlangt; ein klarer 422 ist ehrlicher als eine unbrauchbare Umkehrung. Falls später gewünscht, ist die Erweiterung additiv.
- **Keine Kategorie-Einschränkung.** Siehe proposal.md; die Treffermenge ist klein, `parts[].type.category` und `type.name` stehen dem Dashboard zur Verfügung.
- **`PartOut.id`** direkt am Schema (Id des `SubscriptionPart`); wirkt in beiden Endpunkten, die `PartOut` verwenden. Sortierung der Bestandteile unverändert.

## Risks / Trade-offs

- [Der Filter berücksichtigt alle Bestandteile, auch solche anderer Kategorien (z. B. ein neuer Hofprodukt-Bestandteil neben einem gekündigten Gemüse-Bestandteil)] → trifft fachlich zu (auch das ist eine Änderung der Bestandteile); das Dashboard schränkt bei Bedarf selbst nach `type.category` ein. Im README erwähnen.
- [Definition ändert sich im Dashboard] → die API-Definition ist in der OpenAPI-Beschreibung des Filters ausformuliert; Änderung wäre ein neuer, additiver Filter.
- [Performance: zwei Unterabfragen auf `SubscriptionPart`] → bei einigen hundert Abos unkritisch; Antwortzeit bleibt im bestehenden Rahmen (NFR 10 s bei 500 Einträgen).
- [Ein kündbarer Bestandteil mit `cancellation_date`, aber bereits gesetztem `deactivation_date` zählt nicht als wegfallend] → entspricht der Definition; kein Risiko.
