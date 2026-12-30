# Design

## Context

Motivation siehe proposal.md. Befunde aus gartenberg-dashboard, juntagrico 2.1.3, juntagrico-billing, diesem Repo und dem lokalen Produktionsdump vom 30.12.2026:

- Die Registry kennt nur `daily_job`. Der Runner sperrt über die Eindeutigkeit von (`job`, `due_date`); `Job.due_date(now)` liefert heute den Kalendertag.
- `mail_to_permission` in `gartenberg/jobs/recipients.py` fragt Zuweisungen ab statt `has_perm` und schliesst damit Superuser ohne Zuweisung bereits aus. Es gibt nur einen Text zurück; ob eine Mail hinausging, ist daraus nicht verlässlich zu lesen.
- Heute gäbe es fast nichts zu melden: keine Ersteinschreibung, alle 196 künftigen Einsätze gepinnt, kein inkonsistentes Abo, kein unbezahlter Anteilschein, eine unbezahlte Rechnung unter 30 Tagen.
- Im Dashboard sind für die Ernteverteilung «Abpacken», «Leitung Abpacken» und «Verteilfahrt» hinterlegt. «Abpacken» ist der angezeigte Name der Jobart «Abpacken/Verteilen»; «Verteilfahrt» hat keinen angezeigten Namen. Im selben Tätigkeitsbereich gibt es zudem «Vorabpacken/Bündeln», das nicht gemeldet wird. Nicht mehr verwendete Jobarten benennt GartenBerg mit dem Präfix «ARCHIV» um.
- Inkonsistente Abos, je in einer zurückgerollten Transaktion mit `full_clean()` und `save()` am Dump probiert:

| Änderung am laufenden Abo | juntagrico |
| --- | --- |
| Beitrittsdatum auf heute verschoben | angenommen, Abo inkonsistent |
| Beitrittsdatum geleert | angenommen, Abo inkonsistent |
| einzige Mitgliedschaft gelöscht | abgewiesen (Prüfung am Abo) |
| Bestandteil vor Abobeginn aktiviert | abgewiesen |

  `check_submembership_parent_dates` und `check_subpart_parent_dates` vergleichen je nur mit dem Abo, nie Bestandteil und Beitritt miteinander.
- Einen selbständigen Einsatz legt juntagrico-assignment-request mit einer unsichtbaren Jobart (`visible=False`) an.

## Goals / Non-Goals

**Goals:** Sechs unabhängige Aufgaben auf der vorhandenen Infrastruktur, Empfänger und Protokoll nur an einer Stelle geregelt.

**Non-Goals:** Frei einstellbare Zeitpläne, automatische Wiederholung nach einem Fehler, HTML-Mails, Vorschau der Meldungen, die Prüflücke in juntagrico schliessen.

## Decisions

**Rhythmus über die Fälligkeit.** `Job` erhält eine Funktion, die zu einem Kalendertag den vorgesehenen Tag liefert: den Tag selbst, den Montag der Woche oder den Ersten des Monats. `due_date(now)` gibt ihn zurück, sobald dessen Startstunde erreicht ist, sonst `None`. Neben `daily_job` stehen `weekly_job` und `monthly_job` mit denselben Parametern. Sperre, Nachholen nach einem Ausfall und Protokoll ergeben sich unverändert aus (`job`, `due_date`); Modell und Runner brauchen keine Änderung. Die Aufbewahrung von 90 Tagen ist länger als die längste Periode, die Sperre geht also nicht verloren. Alternative, eine Bedingung «nur montags» in der Aufgabe selbst, verworfen: Fällt der Montag aus, fiele die ganze Woche aus.

**Paket `gartenberg/reports/`** mit `assignments.py`, `subscriptions.py` und `payments.py`. Jede Meldung besteht aus einer Abfrage und einer Funktion `report_…(log)`, die Ids protokolliert und `mail_to_permission` aufruft. Aufgaben in `scheduled.py`, alle mit Startstunde 6, ohne Vorschau:

| Name | Rhythmus | Berechtigung `gartenberg.…` |
| --- | --- | --- |
| `first-signups` | täglich | `receive_first_signups` |
| `unpinned-jobs` | täglich | `receive_unpinned_jobs` |
| `inconsistent-subscriptions` | täglich | `receive_inconsistent_subscriptions` |
| `unpaid-shares` | wöchentlich | `receive_unpaid_shares` |
| `unpaid-bills` | wöchentlich | `receive_unpaid_bills` |
| `distribution-staffing` | monatlich | `receive_distribution_staffing` |

Alternative, eine Sammelaufgabe je Rhythmus wie im Dashboard, verworfen: Fehler, Start von Hand und Protokoll wären nicht mehr je Meldung getrennt.

**Alle sechs Berechtigungen an `JobRun`,** neben `receive_job_failures`. Fünf Meldungen haben kein eigenes Modell, und so stehen in der Datenverwaltung alle beisammen.

**Rückgabe von `mail_to_permission`:** neu ein `NamedTuple` `Mailing(recipients, text)`. Die vier bestehenden Aufrufer verwenden `.text`. Die Ersteinschreibungen vermerken nur, wenn `recipients > 0`.

**Modell `FirstSignupNotice`:** `member` (OneToOne, `CASCADE`) und `notified_at`, `default_permissions = ()`, nicht in der Datenverwaltung registriert, aus demselben Grund wie `EarlyAssignmentEntry`. Vermerkt wird nach dem Versand: Scheitert das Speichern, kommt eine Meldung doppelt, statt verloren zu gehen. Ohne Modell, etwa über das Erstellungsdatum der Zuweisung, geht es nicht: juntagrico speichert keines.

**Abfragen:**

- Ersteinschreibungen: Mitglieder mit `Subquery` auf die früheste Zuweisung mit nicht abgesagtem Job, diese in der Zukunft, ohne Vermerk.
- Nicht gepinnt: juntagricos `with_free_slots()`, dieselbe Regel wie auf der Startseite. Ausgeschlossen sind Jobarten mit `visible=False`. Die Erfassung kommt aus dem ältesten `LogEntry` mit `ADDITION` für `recuringjob` oder `onetimejob`, in einer Abfrage für alle Einsätze. Beim Kopieren in der Datenverwaltung angelegte Einsätze haben teils keinen Eintrag, daher «unbekannt».
- Inkonsistent: Bestandteile mit `activation_date <= heute` und frühestem `join_date` (`Subquery` mit `Min`) leer oder später.
- Anteilscheine: `Share.objects.unpaid().usable()`, erzeugt bis heute minus 30 Tage oder ohne Datum.
- Rechnungen: `paid=False, published=True`, `bill_date` bis heute minus 30 Tage, Zahlungen mit `prefetch_related`; offener Betrag über `Bill.amount_open`.
- Besetzung: `RecuringJob` nach Jobart und Zeitraum in Schweizer Zeit, Zahl der Zuweisungen annotiert.

**Jobarten als Einstellung** `DISTRIBUTION_JOB_TYPES = ('Abpacken', 'Leitung Abpacken', 'Verteilfahrt')`, die Werte aus dem Dashboard. Verglichen wird mit dem angezeigten Namen, ohne einen solchen mit dem Namen (`JobType.get_name`), also mit dem, was auch in der Mail steht. Passt zu einem Eintrag keine Jobart, bricht die Aufgabe ab. Alternative, der ganze Tätigkeitsbereich, verworfen: Er enthält «Vorabpacken/Bündeln», das bisher nicht gemeldet wurde und rund die Hälfte der künftigen Einsätze des Bereichs ausmacht.

**Mails als Text** auf Basis von `juntagrico/mails/admin/base.txt`. Entwürfe, je ohne Gruss und Signatur:

Neue Ersteinschreibungen (2)
```
Diese 2 Mitglieder haben sich zum ersten Mal für einen Arbeitseinsatz eingeschrieben:

- Anna Muster, anna@example.org
  12.03.2027 08:30, Aktionstag
  https://my.gartenberg.ch/my/jobs/4711/
```

Nicht gepinnte Einsätze (1)
```
Dieser künftige Einsatz hat freie Plätze, ist aber nicht gepinnt:

- 12.03.2027 08:30, Aktionstag: 4 freie Plätze
  Erfasst am 05.02.2027 14:10 von Dora Beispiel
  https://my.gartenberg.ch/admin/juntagrico/recuringjob/4711/change/

Bitte beim Einsatz «Pinned» einschalten.
```

Inkonsistente Abos (1)
```
Bei diesem Abo ist ein Bestandteil aktiv, bevor jemand dem Abo beigetreten ist:

- Anna Muster, frühester Beitritt 01.03.2027
  Ganz, aktiv ab 01.01.2027
  https://my.gartenberg.ch/admin/juntagrico/subscription/123/change/

Bitte das Beitrittsdatum oder das Aktivierungsdatum korrigieren.
```

Unbezahlte Anteilscheine (1)
```
Dieser Anteilschein ist seit mindestens 30 Tagen unbezahlt:

- Nr. 321, Anna Muster, erzeugt am 05.01.2027
  https://my.gartenberg.ch/admin/juntagrico/share/321/change/
```

Unbezahlte Rechnungen (2)
```
Diese 2 Rechnungen sind seit mindestens 30 Tagen unbezahlt, offen sind insgesamt CHF 1050.50:

- Nr. 555, Anna Muster, 05.01.2027, Geschäftsjahr 2027
  Betrag CHF 1200.00, offen CHF 750.00
  https://my.gartenberg.ch/admin/juntagrico_billing/bill/555/change/
```

Besetzung der Ernteverteilung Januar 2027
```
Im Januar 2027 sind 1 von 2 Einsätzen der Ernteverteilung unterbesetzt.

Donnerstag, 07.01.2027
- Abpacken: 4 von 6 Plätzen belegt, UNTERBESETZT, 2 frei
  https://my.gartenberg.ch/my/jobs/4711/
- Verteilfahrt: 2 von 2 Plätzen belegt
  https://my.gartenberg.ch/my/jobs/4712/
```

**Beispielmails in der Demo** entstehen mit einem einmaligen Skript, das per stdin an `manage.py shell` geht und nicht ins Repo kommt. Die Fälle brauchen Daten relativ zum heutigen Tag, ein Fixture veraltet deshalb.

## Risks / Trade-offs

- [Erster Einsatz am Tag der Einschreibung] → Er beginnt vor dem nächsten Lauf und wird nicht gemeldet, wie im Dashboard. Die Sofortmail von juntagrico an die Kontaktpersonen deckt den Fall ab.
- [Monatliche Aufgabe scheitert an einem kurzen Mailausfall] → Sie läuft erst im nächsten Monat wieder von selbst. Die Fehlermail weist darauf hin, «Jetzt ausführen» holt sie nach.
- [Einführung mitten in der Periode] → Wöchentliche und monatliche Aufgaben laufen beim ersten Auslösen nach dem Deployment sofort, noch ohne Zuweisung und damit ohne Mail. Danach von Hand starten.
- [Jobart umbenannt oder archiviert] → Fehlermail mit dem Namen, dann `DISTRIBUTION_JOB_TYPES` anpassen; steht in `docs/betrieb.md`.
- [Dashboard und GartenBerg melden parallel] → Zuweisung und Abschalten am selben Tag.
- [Empfängerin ohne Recht für die Datenverwaltung] → Sie erhält die Mail, kann die Links aber nicht öffnen. README weist darauf hin.

## Migration Plan

1. Deployment mit Migration. Solange niemand zugewiesen ist, geht keine Mail hinaus.
2. Die sechs Berechtigungen Personen oder einer Gruppe zuweisen.
3. In der Datenverwaltung die Besetzung für den laufenden Monat einmal von Hand starten, falls das Dashboard sie noch nicht verschickt hat.
4. Im Dashboard die sechs Teilaufgaben entfernen (dort umzusetzen).

Rückbau durch Zurücksetzen von Code und Migration; verloren gehen nur Zuweisungen und die Vermerke der Ersteinschreibungen.
