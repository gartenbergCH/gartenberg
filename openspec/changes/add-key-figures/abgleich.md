# Abgleich mit dem Dashboard

Hält Ursachen fest, keine Produktionswerte (Repository auf GitHub). Durchgeführt am 29.12.2026.

## Stufe 1: gleiche Daten

Originalabfragen des Dashboards gegen die neue Berechnung, auf dem Produktionsdump vom 29.12.2026 in PostgreSQL mit
Stichtag 29.12.2026. Der Aboumsatz wurde statt mit einer Abfrage mit dem PDF-Export verglichen.

| Kennzahlen | Ergebnis |
|---|---|
| Starts, Kündigungen, Erhöhungen, Reduktionen, Ferienstops, verlängerte Probeabos | gleich, alle Jahre 2020 bis 2026 |
| Genossenschafter, aktive Abos, Korbgrössen, Ernteanteile, Hofprodukte | gleich, alle Jahre |
| Geleistete, Soll- und fehlende Einsätze, erfüllte Einsatzpflicht | gleich, alle Jahre |
| Samstage, Samstagseinsätze | gleich, alle Jahre |
| Aboverlauf, Anteilscheinverlauf | gleich, an jedem der 2245 Tage seit Datenbeginn |

Antwortzeit lokal mit Produktionsdaten: Jahreskennzahlen rund 0.15 s, Verlauf über den ganzen Zeitraum rund 0.06 s.

## Stufe 2: im Dashboard angezeigte Werte

Neue Berechnung gegen den PDF-Export vom 29.12.2026.

| Kennzahlen | Ergebnis |
|---|---|
| Aboumsatz | gleich, alle Jahre |
| Genossenschafter 2023 bis 2025 | heute tiefer als gespeichert |
| Geleistete Einsätze 2022, 2024, 2025 | heute um 1 anders als gespeichert |
| übrige | gleich |

Beide Abweichungen (von Patrick am 29.12.2026 bestätigt) kommen von Datenänderungen, nachdem das Dashboard die Jahre gespeichert hatte. Beleg: Auf dem Backup
vom 1.10.2026 ergeben dieselben Abfragen für alle Jahre genau die gespeicherten Werte. Der Vergleich der Datensätze
zwischen diesem Backup und jenem vom 29.12.2026 zeigt:

- **Genossenschafter:** Im November und Dezember 2026 wurden Anteilscheine gelöscht, auf andere Personen übertragen und
  rückwirkend beendet oder wieder geöffnet. Diese Änderungen ergeben zusammen die Differenz jedes Jahres.
- **Geleistete Einsätze:** Anfang November 2026 wurden Zuweisungen vergangener Jahre gelöscht und durch neue auf anderen
  Einsätzen ersetzt. Gelöschte und neue Werte ergeben zusammen die Differenz jedes Jahres.

Die neue Berechnung zeigt damit den richtigeren Stand; das Dashboard übernimmt Korrekturen an abgeschlossenen Jahren nicht.

## Zählregeln

Kein Fehler in den Regeln des Dashboards gefunden, sie sind unverändert übernommen. Einziger Unterschied ist die Erkennung
der Probe-Typen über die Probedauer statt den Namen, auf den Produktionsdaten ohne Wirkung.
