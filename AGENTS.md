# GartenBerg

Projekt-spezifische Anpassungen rund um die [Juntagrico](https://juntagrico.org/)-Plattform
für die Genossenschaft GartenBerg.

## Workflow

- **Keine Feature Branches.** Es wird direkt auf `main` gearbeitet und committet.

## Dokumentation

Bewusst knapp halten, Details gehören nicht ins README:

- [README.md](README.md) — Übersicht der Anpassungen. Neue Funktionen mit ein bis zwei Sätzen ergänzen, neue Berechtigungen
  und überschriebene Seiten in den Tabellen.
- `openspec/specs/` — genaues Verhalten der Funktionen.
- [docs/betrieb.md](docs/betrieb.md) — Einrichtung, Störungen, Umgebungsvariablen; nur was nicht in Oberfläche oder Spec steht.

## E2E-Tests

- Bei allen E2E-Tests, die geschrieben werden, an Schlüsselmomenten Screenshots erstellen (`shot` in `e2e/conftest.py`).
- Jede Testdatei muss für sich allein laufen: Die Dateien werden auf mehrere Stacks mit eigener Datenbank verteilt.
- Vor neuen Tests `e2e/conftest.py` und ähnliche Page Objects lesen: Die Fallstricke stehen dort als Kommentar an der
  betroffenen Stelle. Neue ebenso festhalten, nicht in einem eigenen Dokument.

## Tooling

All runtime commands must be run via `tooling/docker.sh` — never call `python`/`pip`/`manage.py`
directly. This ensures a consistent environment without requiring a local Python installation.

Available commands:
- `tooling/docker.sh test`            — run the Django test suite (parallel, eigene Postgres-Instanz im RAM pro Lauf; seriell, z. B. für `--pdb`, mit `TEST_PROCESSES=1`)
- `tooling/docker.sh lint [args]`     — Ruff-Prüfung (`ruff.toml`, Regeln E/F/B wie juntagrico); `--fix` für automatische Korrekturen; läuft auch in der GitHub-Pipeline
- `tooling/docker.sh manage ...`      — arbitrary Django management command
- `tooling/docker.sh python|pip|ruff|bash ...` — Befehl im venv des Projekts
- `tooling/docker.sh assets [--check]` — Chart.js in der Version aus `package-lock.json` holen bzw. nur vergleichen; `--check` läuft auch in der GitHub-Pipeline
- `tooling/docker.sh runserver [port]` — Entwicklungsserver (DEBUG) mit der Entwicklungsdatenbank; vorher einmal `manage migrate`
- `tooling/docker.sh db-stop`         — Entwicklungsdatenbank stoppen (Daten bleiben im Volume `gartenberg-dev-db`)
- `tooling/docker.sh install`         — Abhängigkeiten im venv neu installieren
- `tooling/docker.sh e2e [tests/test_x.py]` — Playwright-E2E-Tests, verteilt auf vier parallele Compose-Stacks (`E2E_SHARDS`); mit Argument nur die genannten Tests in einem Stack
- `tooling/docker.sh ref-src`         — juntagrico-Quellcode von GitHub als Referenz laden/aktualisieren (nutzt `gh` auf dem Host)
- `tooling/docker.sh demo`            — Instanz mit Demodaten starten (`demo-stop` beendet sie)
- `tooling/docker.sh dump-download`   — neuesten Produktionsdump per ssh von `cyon` nach `dump/dump.sql` holen (gitignored; braucht ssh, nicht in der Sandbox)
- `tooling/docker.sh dump-up`         — Produktionsstand lokal starten (Postgres mit `dump/dump.sql`, App, MailHog auf :8025); `dump-stop` beendet ihn

Python im Container als Host-Benutzer; die Version steht nur im `Dockerfile` (`FROM python:x.y`) und entspricht der Produktion; Dependabot hebt sie deshalb nicht an. Das venv und der pip-Cache liegen persistent unter
`.docker-cache/` (gitignored); Abhängigkeiten werden nur bei geänderter `requirements.txt` neu installiert.
Datenbank ist überall Postgres. `manage`, `runserver`, `python` und `bash` starten bei Bedarf den Container
`gartenberg-dev-db` (Daten im gleichnamigen Volume) und lassen ihn laufen, bis `db-stop` ihn beendet;
`JUNTAGRICO_*` und `DJANGO_SUPERUSER_*` aus der Umgebung werden durchgereicht.

For one-off scripts outside these commands (e.g. `docker run ... manage.py shell`), watch out for:
- Bind-mounting a script into a path already inside the project's own mount (a second `-v` under
  `/opt`) makes Docker create an empty file at that path on the **host** as a mount-point side
  effect. Pipe the script via stdin instead (`cat script.py | docker run -i ...`).
- Plain `docker run` (not through this wrapper) executes as root, so anything Django writes
  (`gartenberg.log`) lands root-owned in the repo and can't be `rm`'d without another container.

## Migrationen

- Erzeugen immer mit App-Namen: `tooling/docker.sh manage makemigrations gartenberg`. Ohne Namen schreibt Django auch
  Migrationen für juntagrico-billing und -assignment-request ins venv.
- Fehlende Migrationen meldet `gartenberg/tests/test_migrations.py` bei jedem Testlauf, `makemigrations --check` von Hand
  ist nicht nötig (auch nicht als Prüfschritt in OpenSpec-Tasks).
- Abweichungen in den beiden Paketen sind bekannt und harmlos: Sie betreffen nur übersetzte Feldbezeichnungen und
  Hilfetexte, nicht das Datenbankschema. Nicht melden.

## Zuständigkeit: GartenBerg vs. juntagrico-Pakete

Geändert wird in diesem Repo. juntagrico, juntagrico-billing, -assignment-request und -pg gehören anderen
Organisationen; Anpassungen erfolgen hier per Override (Templates, Settings, Signale, eigene Views) oder
anderen Erweiterungspunkten, nicht durch Patchen der Pakete. Nur wenn ausdrücklich ein Fix im Paket
gewünscht ist: auf dem Fork `patrickuhlmann/<paket>` in einem Branch arbeiten und einen PR für upstream
vorschlagen (nicht selbst pushen oder mergen ohne Freigabe).

## Referenzcode der juntagrico-Pakete

Viele Features hängen am Verhalten von juntagrico, juntagrico-billing, juntagrico-assignment-request
und juntagrico-pg (Models, Views, Templates, Settings, Signale). Statt im Container oder im
Internet zu suchen, liegt deren Quellcode im Stand des Release-Tags der Version aus `requirements.txt` (von GitHub, `juntagrico/<paket>`) unter
`.reference-src/<paket>/` (gitignored, nur lesen, nie ändern).

- `tooling/docker.sh ref-src` klont die Tags flach (ohne `.git`) und lässt unveränderte Versionen
  aus. Braucht das angemeldete `gh` und läuft deshalb direkt auf dem Host. Nach jedem Versions-Bump in `requirements.txt` (auch Dependabot) erneut ausführen; nicht mehr
  gelistete Pakete werden entfernt. Welche Version vorliegt, steht in `.reference-src/<paket>/.version`.
- Aufgenommen werden alle Pins mit Präfix `juntagrico` aus `requirements.txt`. Eine auskommentierte
  Git-Zeile (eigener Fork) wird nicht berücksichtigt.
- Enthalten sind das ganze Repository inkl. Tests und Doku im Stand des Tags.
- Nach einem Versions-Bump die Pfade der überschriebenen Templates vergleichen: Verschiebt juntagrico ein Template, wird das
  Override am alten Pfad ohne Fehler nicht mehr verwendet.
- Vor dem Implementieren zuerst hier nachlesen (z. B. Template, das überschrieben wird, oder
  Signal/Hook, an dem man sich einhängt), statt anzunehmen.

## Instanz mit Demodaten (manuelles Testen)

`tooling/docker.sh demo` startet Anwendung und MailHog per Compose im Hintergrund, mit den Demodaten aus
`tooling/demo-start.sh` (`generate_testdata`, Benutzer `test`/`karotten-demo`). Anwendung: http://localhost:8000,
Mails: http://localhost:8025. `tooling/docker.sh demo-stop` räumt auf. Die Daten werden bei
jedem Start neu angelegt; weitere Testdaten per `docker compose exec juntagrico ./manage.py shell`. Den
Produktionsstand startet stattdessen `tooling/docker.sh dump-up`.

Fallstricke:
- **Whitelist:** Der Server läuft mit DEBUG, dann versendet das Mail-Backend nur an `WHITELIST_EMAILS`
  (`settings.py`). Demo-Mitglieder mit anderen Adressen ergeben "E-Mail(s) konnten nicht gesendet werden".
  Demo-Mitglieder deshalb mit einer Adresse aus der Whitelist anlegen. Die Empfängerzahl am Senden-Button
  zählt trotzdem alle, der Filter greift erst beim Versand.
- **Standarddaten:** Ein frisches `migrate` legt von juntagrico die Kategorie "Kategorie 1" mit dem Paket
  "Normales Abo" an; sie erscheint in Auswahlfeldern, in der Produktion nicht.
- **Abo-Testdaten:** juntagrico validiert Datumsangaben streng (Enddatum braucht Kündigungsdatum, Bestandteile
  müssen zum Aktivierungsdatum des Abos passen, ein nicht gekündigtes Abo braucht einen aktiven Bestandteil).
  `gartenberg/tests/test_email_category.py` zeigt funktionierende Beispiele.
- Für automatisierte Browser-Tests stattdessen `tooling/docker.sh e2e` (eigener Compose-Stack mit MailHog).
