# Proposal

## Why

Ein ausgeliehener Anteilschein wird nach der Kündigung zurückgenommen, indem er in juntagrico auf ein anderes Mitglied umgehängt wird. Danach muss das Dashboard prüfen, ob das Login des bisherigen Mitglieds gesperrt ist. `login_active` gibt es aber nur am haltenden Mitglied eines Anteilscheins, also nicht mehr für das bisherige.

## What Changes

Rein additiv und schreibgeschützt: ein neuer Endpunkt, keine Migration.

- **Mitglied** (`GET /api/members/{id}`): liefert `id`, `first_name`, `last_name`, `email` und `login_active` für jedes existierende Mitglied, auch deaktivierte und solche ohne Anteilschein oder Abo.
- **Anteilschein:** Antworten bleiben gleich. Nur die Feldbeschreibung von `login_active` in der OpenAPI-Spezifikation nennt nicht mehr «Nur an Anteilscheinen».

### Prüfung der Anforderung

- **Bedarf bestätigt:** Kein bestehender Endpunkt deckt ihn ab. Den Status vor dem Umhängen abzufragen hilft nicht: juntagrico lehnt das Deaktivierungsdatum ab, solange das Mitglied einen bezahlten, nicht zurückbezahlten Anteilschein hält. Die Sperre folgt deshalb in der Regel erst nach dem Umhängen.
- **Umsetzung wie gewünscht:** Pfad, Felder, Regel und Fehlercodes werden übernommen.
- **Lücke bei `404`:** Beim Löschen eines Mitglieds löscht juntagrico auch das Benutzerkonto. Der Endpunkt antwortet dann mit `404`, obwohl das Login sicher weg ist. Behandelt das Dashboard `404` als «nicht abrufbar», bleibt der Schritt für immer offen. Das muss der Abnehmer lösen (siehe Impact).
- **Datenumfang:** Für den Zweck genügten `id` und `login_active`. Name und E-Mail werden trotzdem geliefert, weil sie verlangt sind und eine Verwechslung der Id erkennbar machen. Neu sind damit auch Name und E-Mail von Mitgliedern ohne Anteilschein, Abo oder Rechnung über das Token abrufbar.

Nicht Teil: Liste oder Suche von Mitgliedern, Adresse, IBAN, Bemerkungen, Deaktivierungsdatum, Grund der Sperre, Deaktivieren über die API, Vorbesitzer eines Anteilscheins.

## Capabilities

### New Capabilities
- `api-member-data`: Stammdaten und Login-Status eines Mitglieds per Id, unabhängig von Anteilscheinen und Abos.

### Modified Capabilities
- `api-share-data`: Die Anforderung «Login-Status nur am Anteilschein» lässt `login_active` neu auch am Mitglied zu.

## Impact

- Code: `gartenberg/api.py`, `gartenberg/tests/test_api.py`, `README.md`.
- API: rückwärtskompatibel; die OpenAPI-Spezifikation wächst um einen Pfad und ein Schema.
- Dashboard:
  - Es muss die Id des bisherigen Mitglieds vor dem Umhängen speichern. Der Anteilschein nennt danach nur noch das neue.
  - Es soll nach der Auslieferung `404` mit JSON-Antwort `{"detail": …}` als «Mitglied gelöscht, kein Login mehr» werten. Solange der Endpunkt fehlt, kommt ebenfalls `404`, aber nicht als JSON.
- Datenschutz: Zugang nur mit Token; Aufrufe stehen wie bisher im Zugriffsprotokoll.
- Keine neuen Abhängigkeiten.
