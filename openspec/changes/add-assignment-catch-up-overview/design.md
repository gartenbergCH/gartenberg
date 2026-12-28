# Design

## Context

Motivation siehe proposal.md. Befunde aus juntagrico 2.1.3 und dem lokalen Produktionsdump vom 28.12.2026 (die Live-Datenbank wurde nicht abgefragt):

- «Einsatz nachholen» ist der Name des **Pakets** (`SubscriptionBundle.long_name`, ohne Kategorie). Der einzige Typ darin heisst «1 Einsatz» mit `required_assignments = 1`, Preis 0.
- Es gibt 17 Bestandteile, alle mit Kündigungsdatum und Deaktivierungsdatum 31.12. Einer gilt für ganz 2026, einer für ganz 2027; 15 wurden am 26.12.2026 aktiviert und enden am 31.12.2027, sind also für 2027 gemeint.
- Bestandteile und Soll hängen am Abo, nicht an der Person. Rund die Hälfte der 121 laufenden Abos hat zwei oder mehr Personen.
- `annotate_required_assignments` rechnet das Soll jedes Bestandteils anteilig (Tage / 365) und rundet die Summe. Nachholeinsätze sind im Soll also bereits enthalten.
- `annotate_assignment_counts` zählt alle Zuweisungen im Zeitraum, auch künftige.

## Goals / Non-Goals

**Goals:** Zahlen, die mit `/manage/assignments` übereinstimmen; Anlegen über das Modell, damit juntagricos Prüfungen und Signale greifen.

**Non-Goals:** Eigenes Modell für Nachholeinsätze, Änderungen an juntagrico, Bearbeiten und Löschen.

## Decisions

**Eigenes Modul `gartenberg/catch_up.py`** für Abfragen, Formular und View. `views.py` enthält bereits mehrere unabhängige Themen; ein Modul pro Thema entspricht `depot_changes.py` und `assignment_admin.py`.

**Erkennung über den Paketnamen aus den Settings.** `CATCH_UP_BUNDLE_NAME = 'Einsatz nachholen'`, Vergleich mit `iexact`. Der Typname «1 Einsatz» ist zu unspezifisch. Eine feste Id wäre zwar robust gegen Umbenennen, unterscheidet sich aber zwischen Produktion, Demo und Tests. Für das Anlegen muss genau ein Typ mit `required_assignments=1` im Paket existieren, sonst Hinweis statt Raten.

**Eine Zeile pro Abo**, wie in `/manage/assignments`. Eine Zeile pro Person würde bei Mitbezügern dieselben Einsätze doppelt fordern.

**Jahr eines Nachholeinsatzes ist das Jahr des Deaktivierungsdatums.** Die Überlappung mit dem Jahr wäre näher an juntagricos Soll, würde aber die 15 am 26.12.2026 aktivierten Bestandteile auch 2026 aufführen, obwohl sie dort nur 6/365 Einsatz ausmachen. Ohne Deaktivierungsdatum fordert juntagrico den Einsatz jedes Jahr, deshalb zählt er dann für jedes Jahr ab der Aktivierung.

**View** `CatchUpView` mit `MultiplePermissionsRequiredMixin` und `ListView`, Route `manage/assignments/catch-up`, Name `manage-assignments-catch-up`, vor dem juntagrico-Include. Weil der Name `manage-assignments` enthält, klappt das juntagrico-Menü von selbst auf.

**Abfrage:** Abos über `pk__in` auf die passenden Bestandteile filtern und deren Anzahl per `Subquery` annotieren. Ein direkter Join auf `parts` würde die Summen von `annotate_required_assignments` verfälschen. Bestandteile nach der Jahresregel oben, ohne solche mit gleichem Aktivierungs- und Deaktivierungsdatum. Einsätze:
- `annotate_required_assignments(start, end)`
- `annotate_assignment_counts(start, min(end, heute))` für geleistet
- `annotate_assignment_counts(max(start, morgen), end, prefix='planned_')` für angemeldet

Für vergangene und künftige Jahre ist jeweils einer der Zeiträume leer und ergibt 0. Geleistet plus angemeldet entspricht damit der Zahl in `/manage/assignments`. Alternative, künftige Anmeldungen wie dort mitzuzählen, verworfen: Grün hiesse dann nicht «bereits erledigt».

**Status** als reine Funktion `catch_up_status(done, required, catch_up)`, in der Reihenfolge grün, gelb, rot. In der Tabelle ein Punkt (`bi-circle-fill`) mit Text für Screenreader und `title`, dazu `data-order` zum Sortieren. Dieselben Bezeichnungen speisen die Legende.

**Jahre** über `get_business_year` und `get_business_date_range`, nicht über das Kalenderjahr. Heute ist das gleich, folgt aber der juntagrico-Einstellung.

**Template** erweitert `juntagrico/manage/base.html`. Das liefert Suche, Sortierung und «E-Mails kopieren». Die Personenspalte verwendet das juntagrico-Snippet `members_linked.html`; es verlinkt bereits auf `/manage/account/<id>` und beachtet die Berechtigung. Dafür `cache_members()`.

**Menü:** Override von `juntagrico/menu/admin/assignments.html`, das sich selbst erweitert und im Block `sub` nach `block.super` den Punkt ergänzt. Dasselbe Muster nutzt `manage/assignments.html`. Kein anderes installiertes Paket überschreibt diese Datei. `register_admin_menu` scheidet aus, weil es nur Einträge auf oberster Ebene anlegt.

**Formular** auf derselben Seite, mit juntagricos `MemberSelect2Widget` für die Personensuche, Jahr und Anzahl (Standard 1). Nach Erfolg Redirect auf `?year=<Jahr>`, damit Neuladen nichts doppelt einträgt.

**Bestimmen des Abos:** aktiviertes Abo, dessen Laufzeit das Jahr berührt, mit Mitgliedschaft der Person (beigetreten, nicht vor Jahresbeginn ausgetreten). Als Ende gilt `deactivation_date`, bei gekündigten Abos sonst `end_date`. Für das aktuelle Jahr darf das Ende ausserdem nicht vor heute liegen.

**Anlegen** in `transaction.atomic` mit einzelnem `save()`, nicht `bulk_create`, weil juntagricos Konsistenzprüfung an `pre_save` hängt. Alle Daten werden beim Anlegen gesetzt:
- `activation_date = max(Jahresbeginn, Aktivierung des Abos)`
- `deactivation_date = min(Jahresende, Ende des Abos)`
- `cancellation_date = heute`, da juntagrico ein künftiges Kündigungsdatum ablehnt

Ohne Deaktivierungsdatum würde juntagrico den Einsatz auch im Folgejahr fordern und ein deaktiviertes Abo reaktivieren. Pro Bestandteil wird ein `LogEntry` geschrieben, damit nachvollziehbar bleibt, wer ihn eingetragen hat, wie bisher in der Datenverwaltung.

Alternative `SubscriptionSurcharge` (kennt `required_assignments` und ein Datum) verworfen: API und Dashboard erkennen Nachholeinsätze am Bestandteil.

## Risks / Trade-offs

- [Paket wird umbenannt] → Übersicht wird leer; der Konfigurationshinweis macht es für Personen mit Eintragsrecht sichtbar.
- [Abo beginnt oder endet während des Jahres] → Soll steigt nur anteilig und kann durch Runden unverändert bleiben. Hinweis in der Meldung; «Nachzuholen» zeigt trotzdem die volle Anzahl.
- [Von Hand erfasster Bestandteil ohne Deaktivierungsdatum] → zählt in jedem Folgejahr. Das entspricht juntagricos Soll und wird in der Übersicht dadurch sichtbar.
- [Abo wird nach dem Eintragen fürs nächste Jahr gekündigt] → Bestandteil bleibt wie bei manueller Erfassung bestehen, Korrektur in der Datenverwaltung.
- [Bestandteile mit Preis 0 in der Rechnungsstellung] → unverändert zum heutigen Vorgehen.

## Migration Plan

Keine Migration. Rückbau durch Zurücksetzen des Codes; eingetragene Bestandteile bleiben gültig.
