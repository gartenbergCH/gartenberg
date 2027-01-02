# Design

## Context

Motivation siehe proposal.md. Die Grundlage steht: `weekly_job` für den Rhythmus, `mail_to_permission` für Empfänger und Protokoll (fragt Zuweisungen ab, nicht `has_perm`, schliesst Superuser ohne Zuweisung also aus).

Zwei Begriffe von Geschäftsjahr treffen aufeinander:

- juntagrico berechnet es aus `BUSINESS_YEAR_START` (1. Januar), `juntagrico.util.temporal`.
- juntagrico-billing speichert es als `BusinessYear` mit `start_date`, `end_date` und freiwilligem `name`, von Hand in der Datenverwaltung angelegt. Nur dieses kann fehlen.

## Goals / Non-Goals

**Goals:** Eine weitere Meldung nach dem Muster der bestehenden, ohne Änderung an Registry, Runner oder Versand.

**Non-Goals:** Vorschau, eigene Seite, Prüfung auf überlappende oder unbenannte Geschäftsjahre, Vorausfüllen des Formulars.

## Decisions

**Vorhanden ist das Jahr, wenn ein `BusinessYear` heute abdeckt:** `start_date <= heute <= end_date`, mit `timezone.localdate()`. Alternativen verworfen: Der Name ist freier Text und darf fehlen. Ein genauer Vergleich mit dem berechneten Beginn meldete ein Jahr, das bewusst anders erfasst ist, jede Woche von neuem.

**Zeitraum in der Mail** aus `get_business_date_range(get_business_year(heute))`. So steht er an einer Stelle, in `BUSINESS_YEAR_START`.

**Eigenes Modul `gartenberg/reports/business_year.py`** mit `current_business_year_exists()` und `report_missing_business_year(log)`. `payments.py` handelt von unbezahlten Posten, die Spezifikation ist ebenfalls getrennt.

**Aufgabe `missing-business-year`,** «Fehlendes Geschäftsjahr melden», `weekly_job` mit Startstunde 6, in `scheduled.py` nach `unpaid-bills`. Täglich wäre für etwas, das ein paar Tage warten kann, zu häufig; monatlich liesse nach einer übersehenen Mail zu viel Zeit verstreichen.

**Berechtigung `receive_missing_business_year`,** «Meldung eines fehlenden Geschäftsjahrs erhalten», an `JobRun` wie die übrigen Meldungen ohne eigenes Modell. Migration `0028` mit `AlterModelOptions`.

**Link** auf `admin:juntagrico_billing_businessyear_add`. Er braucht das Recht, Geschäftsjahre hinzuzufügen; die neue Berechtigung gibt es nicht. Das README hält es fest wie bei den anderen Meldungen.

**Gemeinsame Tests anpassen.** In `test_reports.py` ist hier das Fehlen eines Datensatzes der Anlass, umgekehrt zu den übrigen Meldungen: `add_cases` legt heute ein Geschäftsjahr bis und mit heute an, das gestern enden muss, und `test_ohne_anlass` braucht ein laufendes.

## Risks / Trade-offs

- [Ohne Zuweisung bleibt die Meldung still] → Das Ergebnis im Protokoll nennt die fehlende Zuweisung, wie bei allen Meldungen.
- [Nach dem Deployment läuft die Aufgabe beim nächsten Auslösen, noch ohne Zuweisung, und dann erst am folgenden Montag wieder] → Nach dem Zuweisen unter «Aufgabenläufe» mit «Jetzt ausführen» starten.
- [Falsch erfasstes Enddatum, etwa 31.12. des Folgejahrs, unterdrückt die Meldung im nächsten Jahr] → Hingenommen; das Jahr gilt dann auch für juntagrico-billing als laufend.

## Migration Plan

Deployen samt `migrate`, Berechtigung zuweisen, Aufgabe einmal von Hand starten. Zurück: vorherige Version deployen; die überzählige Berechtigung stört nicht.
