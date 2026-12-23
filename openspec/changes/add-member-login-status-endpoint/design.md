# Design

## Context

`login_active` und sein Resolver stehen in `MemberBankOut` (`gartenberg/api.py`), zusammen mit Adresse und IBAN. `MemberOut` hat die vier Stammdaten, steckt aber auch in Rechnungen und wird von `MemberDetailOut` (Hauptbezüger der Abos) geerbt. Beide dürfen das Feld nicht erhalten.

Unter `/members/{id}` gibt es bisher nur `/work-history`.

## Goals / Non-Goals

**Goals:** Eine einzige Stelle für Regel und Beschreibung von `login_active`.

**Non-Goals:** Umbau der übrigen Mitglied-Schemas.

## Decisions

- **Neues Schema `MemberLoginOut(MemberOut)`** mit `login_active` und Resolver; `MemberBankOut` erbt neu davon statt von `MemberOut`. django-ninja vererbt Resolver an Unterklassen, die Regel steht also nur einmal. Der Name `MemberBankOut` bleibt, weil er in der öffentlichen Spezifikation steht. Alternative: Hilfsfunktion und Feld in zwei Schemas. Verworfen, weil die Beschreibung doppelt gepflegt würde.
- **Reihenfolge der Felder:** Durch die Vererbung steht `login_active` am Anteilschein vor der Adresse statt am Schluss. Felder und Werte bleiben gleich; die Reihenfolge ist in JSON ohne Bedeutung.
- **Eigener Endpunkt statt Feld in `work-history`:** Diese liefert zwar jedes Mitglied, berechnet aber alle Abos und Einsätze. Die bestehenden Spezifikationen schliessen `email` und `login_active` dort ausdrücklich aus.
- **`get_object_or_404(Member.objects.select_related('user'), pk=id)`** ohne weiteren Filter: Deaktivierte Mitglieder müssen gefunden werden. `ERRORS` und das Bearer-Token gelten wie bei den übrigen Endpunkten.
- **Beschreibung:** «Nur an Anteilscheinen.» entfällt bei `login_active`, bei `iban` bleibt es. Der Endpunkt beschreibt, dass auch deaktivierte Mitglieder geliefert werden und `404` heisst, dass es das Mitglied nicht (mehr) gibt.

## Risks / Trade-offs

- [Ids sind fortlaufend; mit dem Token lassen sich Name und E-Mail aller Mitglieder durchprobieren] → Das Token gibt schon heute Zugriff auf die meisten dieser Daten samt Adresse und IBAN. Aufrufe werden protokolliert. Eine Einschränkung auf frühere Halter ist nicht möglich, weil juntagrico keinen Verlauf der Halter führt.
- [Dashboard wertet `404` eines gelöschten Mitglieds als «nicht abrufbar»] → Bedeutung in der OpenAPI-Beschreibung und Hinweis an den Abnehmer.
