# Design

## Context

Siehe proposal.md. Stand in `gartenberg/api.py`: `PartOut` liefert `type`, `activation_date`, `cancellation_date`, `deactivation_date`; `SubscriptionOut` und `HistorySubscriptionOut` liefern zusätzlich `start_date` und `end_date` des Abos. `get_work_history` lädt alle Abos mit `Q(subscriptionmembership__member) | Q(primary_member)` ohne Datumsfilter. In juntagrico 2.1.3 hat nur das Abo `start_date`/`end_date`; `SubscriptionPart` erbt nur die vier State-Daten aus `SimpleStateModel`. `check_subpart_parent_dates` verlangt, dass ein aktivierter Bestandteil ein aktiviertes Abo hat, erlaubt aber Daten in der Zukunft.

## Goals / Non-Goals

**Goals:**
- Dem Dashboard eine eindeutige, testbare Regel für den Zeitraum eines Bestandteils geben.
- Den optionalen Mitglieds-Filter auf der Abo-Liste anbieten.

**Non-Goals:**
- Keine neuen Felder an `PartOut`, keine Schreibzugriffe, keine Änderung an juntagrico.
- Keine Prüfung, ob der Bestandteil das ganze Folgejahr abdeckt; das entscheidet das Dashboard mit den Rohdaten.

## Decisions

- **Kein `start_date`/`end_date` am Bestandteil.** Alternative: abgeleitete Felder (`start_date = activation_date ?? abo.start_date`). Verworfen: zwei Quellen für dieselbe Aussage, und ein abgeleitetes `end_date = null` würde «offen» als Zeitraumende ausgeben. Das Dashboard hat alle Rohdaten bereits (`parts[]` und Abo-Daten) und rechnet selbst; die Regel steht in der OpenAPI-Beschreibung, damit sie nicht geraten werden muss.
- **Ableitungsregel** (Beginn `activation_date` → Abo-`start_date`; Ende `deactivation_date` → Abo-`deactivation_date` → Abo-`end_date` → offen) folgt dem juntagrico-Modell: Bestandteil-Daten haben Vorrang, `start_date` des Abos ist der Wunschstart (Standard 1.1. des nächsten Geschäftsjahrs), `end_date` entsteht nur bei Kündigung.
- **Filter `member_id`** als `Q(primary_member_id=…) | Q(subscriptionmembership__member_id=…)` mit `distinct()`, wie `get_work_history`, damit ein Abo nie doppelt erscheint und `count` stimmt. Ein Mitgliedschaftseintrag ohne `join_date` (Beitritt ausstehend) zählt als Treffer: für Abos des Folgejahrs sind Mitglieder oft noch nicht beigetreten.
- **`type.name` unverändert.** Der Name ist in juntagrico frei editierbar; `type.id` ist der stabile Schlüssel und wird bereits geliefert. Das Dashboard soll die Id nach dem ersten Treffer konfigurieren oder weiter per Namens-Teilstring suchen.

## Risks / Trade-offs

- [Das Ende ist oft `null`, weil der Koordinator kein `deactivation_date` am Bestandteil setzt] → Doku und Rückmeldung ans Dashboard: offenes Ende nicht als «bis 31.12.» deuten, sondern anzeigen oder den Koordinator darauf hinweisen.
- [Dashboard erwartet `start_date`/`end_date` am Bestandteil] → Rückmeldung zur Anforderung (Teil der Aufgaben); da das Dashboard laut Anforderung bereits auf Abo-`start_date` ausweicht, entsteht kein Mehraufwand.
- [`member_id` am Abo liefert mehr Abos als nötig (auch beendete)] → bewusst; das Dashboard filtert zusätzlich per Typname und Datum.
