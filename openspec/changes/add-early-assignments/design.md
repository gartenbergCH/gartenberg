# Design

## Context

Motivation siehe proposal.md. Befunde aus gartenberg-dashboard, juntagrico 2.1.3, diesem Repo und dem lokalen Produktionsdump vom 30.12.2026:

- juntagrico rechnet einen Einsatz über `assignments_in_subscription_membership` an: `join_date <= time__date` und `leave_date` leer oder `>= time__date`. Beide Randtage zählen. `SubscriptionMembership.joined()` und `left()` zählen den Austrittstag dagegen nicht und taugen hier nicht.
- `join_date` ist leer, solange der Beitritt aussteht. Solche Einsätze werden verfrüht, sobald das Datum gesetzt ist.
- Im Dump gibt es 3 verfrühte Einsätze (einer von 2022, zwei von 2025).
- Der Titel eines Einsatzes hängt am polymorphen `Job` (`RecuringJob.type.get_name` oder `OneTimeJob.get_name`).
- `members_with_permission(codename)` in `gartenberg/jobs/recipients.py` liefert aktive Mitglieder mit Zuweisung am Benutzer oder über eine Gruppe, ohne Superuser.
- Versand samt «niemand zugewiesen» und Protokollzeile steht heute dreimal fast gleich da: `tellidepot.py`, `brevo/blocked.py`, `brevo/sync.py`. Die beiden Brevo-Stellen halten Adressen aus Mailfehlern vom Protokoll fern, `tellidepot.py` nicht.

## Goals / Non-Goals

**Goals:** Dieselbe Regel wie juntagricos Anrechnung, in einer einzigen Abfrage für Seite, Bestätigung und Mail.

**Non-Goals:** Nachträge automatisch erkennen (ein nachgetragener Einsatz ist von einem gewöhnlichen nicht zu unterscheiden), Änderungen an juntagricos Anrechnung.

## Decisions

**Modul `gartenberg/early_assignments.py`** für Abfrage, Bestätigung, Meldung und Views, wie `catch_up.py`.

**Abfrage `early_assignments()`** auf `Assignment`:

- `job__canceled=False`, `job__time__lte=now`
- `~Exists(...)` für eine Mitgliedschaft am Einsatztag, mit `job__time__date` wie bei juntagrico (rechnet in `TIME_ZONE`, also Schweizer Zeit)
- Annotation `subscription_start` als `Subquery` auf den frühesten `join_date` nach dem Einsatztag; ohne Wert fällt der Einsatz weg
- `select_related` für Mitglied und Bestätigung; Jobs mit ihren Typen werden so geladen, dass die Zahl der Abfragen nicht mit den Zeilen wächst

Alternative, Mitgliedschaften in Python zu vergleichen, verworfen: lädt alle Einsätze aller Jahre.

**Modell `EarlyAssignmentEntry`** hält nur die Bestätigung; der Status wird abgeleitet, wie bei `TellidepotChatEntry`:

```
assignment         OneToOne -> juntagrico.Assignment, on_delete=CASCADE
confirmed_at       DateTime
confirmed_by       ForeignKey -> User, null, on_delete=SET_NULL
confirmed_by_name  Char(150), Kopie des Namens
```

`CASCADE`, weil eine Bestätigung ohne Einsatz keinen Zweck hat und Löschen nicht blockieren darf. Die Namenskopie bleibt lesbar, wenn das Konto gelöscht ist; ohne Mitglied steht dort der Benutzername. Das Modell kommt nicht in die Datenverwaltung, sonst verlangte Django beim Löschen eines Einsatzes auch dafür ein Recht.

**Zwei getrennte Rechte.** Sehen und Bestätigen hängen an juntagricos `view_assignment`/`change_assignment`, wie «Nachholen» und «Jahresvergleich» und wie das umgebende Menü. Nachtragen erfordert ohnehin das Recht zum Ändern. Die neue Berechtigung `gartenberg.receive_early_assignments` steuert nur die Mail, wie `receive_job_failures`. Alternative, eine Berechtigung für Seite und Mail wie bei Tellidepot, verworfen: Wer nur die Seite braucht, bekäme die tägliche Mail. Sie hängt am neuen Modell, mit `default_permissions = ()`.

**Superuser:** `has_perm` ist für sie immer wahr, deshalb fragt die Meldung nicht `has_perm`, sondern die Zuweisungen über `members_with_permission`. Ein Superuser erhält die Mail, sobald ihm die Berechtigung ausdrücklich oder über eine Gruppe zugewiesen ist.

**Gemeinsamer Versand** `mail_to_permission(codename, subject, template, context, log)` in `gartenberg/jobs/recipients.py`: Empfänger bestimmen, versenden, Protokollzeile, Ergebnissatz zurückgeben; ohne Zuweisung der Satz mit dem Namen der Berechtigung. Ein Versandfehler wird zu einer Ausnahme, die nur den Fehlertyp nennt; das Original bleibt als `__cause__` im Log. Die drei bestehenden Stellen werden umgestellt, statt eine vierte Kopie anzulegen. Damit gelangen auch bei Tellidepot keine Adressen mehr ins Protokoll. Die Protokollzeile nennt überall die Ids der Empfänger, wie heute bei Tellidepot. `sync.py` fängt den Versandfehler weiterhin selbst ab, weil sein Ergebnis auch den Abgleich enthält. Die Fehlermail in `runner.py` bleibt eigenständig, sie hat einen anderen Rückfall.

**Routen** `manage/assignments/early` (`manage-assignments-early`) und `manage/assignments/early/<int:pk>/confirm` (`manage-assignments-early-confirm`, nur POST). Der Name klappt das Untermenü auf. Der Menüpunkt kommt in den bestehenden Override `juntagrico/menu/admin/assignments.html`.

**Bestätigen:** zuerst den bestehenden Vermerk prüfen, dann, ob der Einsatz noch in `early_assignments()` ist, dann `get_or_create`. Die Eindeutigkeit von `assignment` entscheidet bei gleichzeitigen Klicks. Danach immer Redirect mit Meldung.

**Seite** erweitert `juntagrico/manage/base.html` (Suche, Sortierung). Die Reihenfolge kommt vom Server, die Tabelle startet mit `config.order = []`. Datumsspalten erhalten `data-order`. «E-Mail senden» entfällt wie bei Tellidepot, weil es weitere Rechte braucht.

**Mail** als Text auf Basis von `juntagrico/mails/admin/base.txt`, wie die übrigen Meldungen. Aufgabe `early-assignments`, Startstunde 6, ohne Vorschau: Die Seite zeigt bereits, was gemeldet würde.

## Risks / Trade-offs

- [juntagrico ändert die Zählregel] → Ein Test vergleicht an den Randtagen mit `annotate_assignment_counts`: Ein Einsatz ist nie zugleich angerechnet und verfrüht.
- [Empfängerin ohne Recht auf Arbeitseinsätze] → Sie erhält die Mail, kann die Links aber nicht öffnen. README nennt beide Rechte.
- [Beitritt liegt in der Zukunft] → Der Einsatz wird schon gemeldet, lässt sich aber erst innerhalb der Laufzeit sinnvoll nachtragen. Wie im Dashboard; der Abobeginn steht in der Mail.
- [Bestätigt, ohne nachzutragen] → nicht erkennbar. Zeitpunkt und Name sind festgehalten.
- [Versehentlich bestätigt] → keine Rücknahme auf der Seite, wie im Dashboard. Korrektur nur über die Datenbank.
- [Umstellung der drei Versandstellen] → Bestehende Tests decken Empfänger und Texte ab; angepasst werden nur Formulierungen.

## Migration Plan

1. Deployment mit Migration. Solange niemand die Berechtigung hat, geht keine Mail hinaus.
2. Auf der Seite die im Dashboard bereits nachgetragenen Einsätze bestätigen.
3. «Meldung verfrühter Arbeitseinsätze erhalten» den zuständigen Personen oder einer Gruppe zuweisen.
4. Im Dashboard Teilaufgabe und Seite entfernen (dort umzusetzen). Bis dahin melden beide Systeme.

Rückbau durch Zurücksetzen des Codes und der Migration; verloren gehen nur die Bestätigungen.
