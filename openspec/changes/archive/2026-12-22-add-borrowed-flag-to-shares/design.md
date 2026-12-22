# Design

## Context

`Share` gehört juntagrico und wird hier nicht gepatcht (AGENTS.md). Für Zusatzdaten an fremden Modellen gibt es im Repo bereits ein Muster: `SubscriptionTypeProductSize` ist ein eigenes Modell mit `OneToOneField`, eingehängt als Inline über `addons.config.register_model_inline`. `ShareAdmin` erbt von `BaseAdmin` und übernimmt so registrierte Inlines.

juntagrico erzeugt Anteilscheine an mehreren Stellen (Anmeldung, Nachbestellung, Admin), ohne von unserem Modell zu wissen. Ein fehlender Datensatz ist also der Normalfall.

## Goals / Non-Goals

**Goals:** Bedienung wie ein normales Feld am Anteilschein; keine zusätzliche Abfrage pro Anteilschein in API und Liste.

**Non-Goals:** Ein allgemeines Modell für Ausleihen (Verleiher, Zeitraum, Rückgabe).

## Decisions

- **Eigenes Modell `ShareLoan`** mit `share` (`OneToOneField` auf `juntagrico.Share`, `CASCADE`, `related_name='share_loan'`) und `borrowed` (`BooleanField`, Standard `False`, Label «Ausgeliehen»). Alternativen:
  - Feld per `add_to_class` an `Share`: Die Migration läge im Paket juntagrico und ginge beim nächsten Update verloren.
  - Fork von juntagrico: dauernder Pflegeaufwand für ein GartenBerg-spezifisches Feld.
  - Text in `notes`: für die API nicht zuverlässig auswertbar.
- **Kein Datensatz bedeutet `False`.** Keine Datenmigration und kein Signal, das zu jedem Anteilschein einen Datensatz anlegt.
- **Inline mit genau einer Zeile:** `StackedInline`, `min_num = 1`, `max_num = 1`, `extra = 0`, `can_delete = False`. Die Checkbox ist damit immer sichtbar, ohne «Hinzufügen» und ohne «Entfernen». Bleibt sie leer, legt Django keinen Datensatz an. Alternative: Formular des `ShareAdmin` in `ready()` ersetzen wie in `bill_admin.py`. Verworfen, weil dann das Speichern in ein zweites Modell selbst gebaut werden müsste.
- **Rechte vom Anteilschein ableiten:** Das Inline prüft `juntagrico.view_share`, `change_share` und `add_share` statt der Rechte an `ShareLoan`. Sonst wäre die Checkbox für alle ausser Superusern unsichtbar, bis jemand das Recht zusätzlich vergibt. Wer nur `change_share` hat, muss auch den ersten Datensatz anlegen können; `has_add_permission` akzeptiert deshalb `add_share` oder `change_share`. `ShareLoan` erhält keinen eigenen Admin, womit auch das Löschen eines Anteilscheins kein Zusatzrecht verlangt. Ohne Änderungsrecht ist `borrowed` zusätzlich über `get_readonly_fields` schreibgeschützt, weil Django die Zeile ohne Datensatz sonst als Eingabefeld zeigt.
- **API-Feld `borrowed` an `ShareOut`**, nicht an `member`: Es ist eine Eigenschaft des Anteilscheins. Der Name ist englisch wie alle Felder und beschreibt die Sicht des haltenden Mitglieds; `loaned` liesse die Richtung offen.
- **`select_related('member__user', 'share_loan')`** in `_shares()`: Der Join über die umgekehrte Eins-zu-eins-Beziehung merkt sich auch fehlende Datensätze. Der Resolver behandelt das Fehlen als `False`.
- **Spalte über Template-Overrides:** `show.html` und `canceled.html` unter `gartenberg/templates/juntagrico/manage/share/` erweitern die gleichnamigen juntagrico-Templates und ergänzen mit `{{ block.super }}` die Blöcke `inner_list_head`, `inner_list_foot` und `inner_list_entry`, wie es `manage/subscription/show.html` im Repo schon macht. Die Kopfzelle erhält die Klasse `filter`; Filterfeld und Sortierung liefert dann das vorhandene Tabellen-Skript. Die Spalte steht vor «Notizen». `canceled.html` braucht ein eigenes Override, weil es die Blöcke von `show.html` ersetzt. Die übrigen Listen erben zwar von diesem Template, ersetzen aber die Blöcke und bleiben unverändert.
- **Eigene Views für `manage/share` und `manage/share/canceled`:** Unterklassen von juntagricos `ShareView` und `ShareCanceledView`, die nur die Abfrage um `share_loan` ergänzen, in `gartenberg/urls.py` vor dem juntagrico-Catch-all unter den bestehenden Namen `manage-share` und `manage-share-canceled` (wie `email-write`). Alternative: nur das Template überschreiben. Verworfen, weil dann jede Zeile eine eigene Abfrage auslöst.

## Risks / Trade-offs

- [`Share` ist polymorph, die umgekehrte Beziehung könnte trotz `select_related` nachgeladen werden] → Der bestehende Test für die konstante Abfragezahl wird um Anteilscheine mit und ohne Flag erweitert.
- [juntagrico ändert Blocknamen oder die Abfrage der Liste] → Ein Test prüft Spalte und Werte und schlägt beim Update an.
- [Die Listen lösen schon vor dieser Änderung eine Abfrage pro Zeile aus: juntagrico prüft in jeder Mitgliederzeile die Gruppe «impersonators»] → Betrifft alle Mitgliederlisten und ist nicht Teil dieser Änderung; der Test klammert diese Prüfung aus.
- [Noch nicht markierte Anteilscheine erscheinen als nicht ausgeliehen] → Vor der Nutzung für Rückzahlungen einmalig nachtragen und den Abnehmer informieren.
- [Die Checkbox steht in einem eigenen Block unter den Feldern des Anteilscheins] → In Kauf genommen; der Block heisst «Ausleihe».

## Migration Plan

`migrate` legt die Tabelle an. Rollback: Code zurücksetzen und Migration rückgängig machen; dabei gehen nur die erfassten Flags verloren.
