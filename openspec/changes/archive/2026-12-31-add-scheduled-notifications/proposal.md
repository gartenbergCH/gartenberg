# Proposal

## Why

Sechs wiederkehrende Meldungen an die Verantwortlichen verschickt heute noch das separate gartenberg-dashboard, anhand einer nächtlichen Kopie der Betriebsdaten und an fest hinterlegte Adressen. Das Dashboard wird schrittweise abgelöst; nach Tellidepot, Kontaktsync und verfrühten Einsätzen folgen diese Meldungen. Wer was erhält, soll sich neu je Meldung über eine Berechtigung steuern lassen.

## What Changes

| Meldung | Rhythmus | Neue Berechtigung |
| --- | --- | --- |
| Ersteinschreibungen: Mitglieder, die sich zum ersten Mal für einen Einsatz eingeschrieben haben | täglich | Meldung von Ersteinschreibungen erhalten |
| Nicht gepinnte Einsätze: künftig, nicht abgesagt, mit freien Plätzen | täglich | Meldung nicht gepinnter Einsätze erhalten |
| Inkonsistente Abos: Bestandteil aktiv, bevor jemand dem Abo beigetreten ist | täglich | Meldung inkonsistenter Abos erhalten |
| Anteilscheine, seit mindestens 30 Tagen unbezahlt | montags | Meldung unbezahlter Anteilscheine erhalten |
| Rechnungen, seit mindestens 30 Tagen unbezahlt | montags | Meldung unbezahlter Rechnungen erhalten |
| Ernteverteilung: Besetzung des Folgemonats | am 1. des Monats | Meldung zur Besetzung der Ernteverteilung erhalten |

- Eine Mail geht nur an Personen, denen die Berechtigung am Benutzer oder über eine Gruppe zugewiesen ist. Superuser ohne Zuweisung erhalten keine.
- Ohne Anlass geht keine Mail hinaus.
- Die Aufgabenläufe kennen neu auch wöchentliche und monatliche Aufgaben. Fällt der Cronjob am vorgesehenen Tag aus, läuft die Aufgabe beim nächsten Auslösen derselben Woche bzw. desselben Monats.

**Inkonsistente Abos sind weiterhin möglich.** Geprüft mit juntagrico 2.1.3 am Produktionsstand vom 30.12.2026: Ein Bestandteil vor Abobeginn und das Entfernen der einzigen Mitgliedschaft werden abgewiesen. Ein späteres oder geleertes Beitrittsdatum bei laufendem Abo wird dagegen angenommen. Aktuell gibt es keinen Fall. Die Meldung wird deshalb übernommen und bleibt im Normalfall still.

Abweichungen vom Dashboard (UC-009, UC-015):

- Massgebend sind die aktuellen Daten statt der nächtlichen Kopie.
- Die Jobarten der Ernteverteilung sind dieselben wie heute im Dashboard hinterlegt: «Abpacken», «Leitung Abpacken» und «Verteilfahrt». Fehlt künftig eine davon, schlägt die Aufgabe fehl, statt still zu wenig zu melden.
- Stornierte, also vor der Bezahlung gekündigte Anteilscheine werden nicht mehr als unbezahlt gemeldet.
- Mails sind reiner Text wie alle Meldungen von GartenBerg, statt HTML-Tabellen. Unterbesetzte Einsätze sind mit Worten statt mit Farbe gekennzeichnet.

Nicht enthalten: neue Seiten, Mahnungen an Mitglieder, Import der bereits gemeldeten Ersteinschreibungen (aktuell hat niemand einen ersten Einsatz in der Zukunft), Abschalten der Meldungen im Dashboard (anderes Repository).

juntagrico meldet einen ersten Einsatz bereits sofort an die Kontaktpersonen des Einsatzes. Das bleibt; die tägliche Meldung ist die Sammelmeldung für Personen, die unabhängig vom Einsatz zuständig sind.

## Capabilities

### New Capabilities

- `assignment-reports`: Meldungen zu Arbeitseinsätzen: Ersteinschreibungen, nicht gepinnte Einsätze, Besetzung der Ernteverteilung.
- `subscription-consistency-report`: Meldung von Abos, deren Daten sich widersprechen.
- `unpaid-items-reports`: Meldungen über unbezahlte Anteilscheine und Rechnungen.

### Modified Capabilities

- `scheduled-jobs`: wöchentliche und monatliche Aufgaben; «Kein doppelter Lauf» und «Nie gleichzeitig» gelten je Fälligkeit statt je Kalendertag; gemeinsame Regel für die Empfänger einer Meldung.

## Impact

- Code: neues Paket `gartenberg/reports/`, sechs Mail-Templates, Registrierung in `gartenberg/scheduled.py`, Erweiterung von `gartenberg/jobs/registry.py` und `recipients.py`, eine Einstellung mit den Jobarten.
- Datenbank: eine Migration mit sechs Berechtigungen und einer Tabelle, die festhält, wessen Ersteinschreibung gemeldet ist.
- Betrieb: nach dem Deployment Berechtigungen zuweisen und die Meldungen im Dashboard abschalten.
- Personendaten: Die Mails enthalten Namen und offene Beträge. Das Protokoll nennt nur Ids.
- Doku: README, `docs/betrieb.md`.
- Keine neue Abhängigkeit, keine Änderung an der API oder an juntagrico.
