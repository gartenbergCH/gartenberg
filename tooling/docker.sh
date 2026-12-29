#!/usr/bin/env bash
set -euo pipefail

CMD="${1:-}"
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

CURRENT_USER="$(id -u):$(id -g)"
# Python-Version nur im Dockerfile pflegen: Dependabot hebt sie dort an, CI und compose-dump.yml folgen.
PYTHON_IMAGE="$(sed -n 's/^FROM \(python:[^ ]*\).*/\1/p' "${PROJECT_ROOT}/Dockerfile")"
[ -n "${PYTHON_IMAGE}" ] || { echo "FROM python:x.y fehlt im Dockerfile" >&2; exit 1; }
export PYTHON_IMAGE
CACHE_DIR="${PROJECT_ROOT}/.docker-cache"

TTY_ARGS=(-i)
[[ -t 0 && -t 1 ]] && TTY_ARGS=(-it)

# Python im Container als Host-Benutzer (keine root-eigenen Dateien im Repo). Das venv und der
# pip-Cache liegen persistent unter .docker-cache (gitignored), damit nicht jeder Lauf alle
# Abhängigkeiten neu installiert.
py_run() {
  docker run --rm "${TTY_ARGS[@]}" "${EXTRA_ARGS[@]}" \
    --user "${CURRENT_USER}" \
    -e HOME=/tmp \
    -e PIP_CACHE_DIR=/pip-cache \
    -e PIP_DISABLE_PIP_VERSION_CHECK=1 \
    -e VIRTUAL_ENV=/venv \
    -e PATH=/venv/bin:/usr/local/bin:/usr/bin:/bin \
    -e JUNTAGRICO_SECRET_KEY=dummy \
    -e JUNTAGRICO_DATABASE_NAME=/data/gartenberg.db \
    $(compgen -e | grep -E '^(JUNTAGRICO_|DJANGO_SUPERUSER_)' | sed 's/^/-e /') \
    -v "${PROJECT_ROOT}:/opt" \
    -v "${CACHE_DIR}/venv:/venv" \
    -v "${CACHE_DIR}/pip:/pip-cache" \
    -v "${CACHE_DIR}/data:/data" \
    -w /opt \
    "${PYTHON_IMAGE}" "$@"
}

# Abhängigkeiten (requirements.txt und requirements-dev.txt) nur installieren, wenn sich diese seit der letzten Installation geändert hat.
ensure_deps() {
  local stamp="${CACHE_DIR}/venv/.requirements.sha256" hash
  mkdir -p "${CACHE_DIR}/venv" "${CACHE_DIR}/pip" "${CACHE_DIR}/data"
  hash="$(cat "${PROJECT_ROOT}/requirements.txt" "${PROJECT_ROOT}/requirements-dev.txt" | sha256sum | cut -d' ' -f1)-${PYTHON_IMAGE}"
  if [[ "${1:-}" == force || ! -f "${CACHE_DIR}/venv/pyvenv.cfg" || "$(cat "${stamp}" 2>/dev/null)" != "${hash}" ]]; then
    echo ">> Installiere Abhängigkeiten ..." >&2
    py_run sh -c 'rm -rf /venv/* /venv/.[!.]* 2>/dev/null; python -m venv /venv && pip install --quiet -r requirements.txt -r requirements-dev.txt' >&2
    echo "${hash}" > "${stamp}"
  fi
}

EXTRA_ARGS=()

case "$CMD" in
  install)
    ensure_deps force
    ;;
  test)
    # Optional Testlabels, z. B.: tooling/docker.sh test gartenberg.tests.test_axes
    ensure_deps
    shift
    py_run python manage.py test "${@:-gartenberg}"
    ;;
  manage)
    # Beliebiges Django-Kommando, z. B.: tooling/docker.sh manage makemigrations gartenberg
    ensure_deps
    shift
    py_run python manage.py "$@"
    ;;
  python|pip|ruff|bash)
    # Im venv des Projekts, z. B.: tooling/docker.sh python -c "import juntagrico"
    ensure_deps
    shift
    py_run "$CMD" "$@"
    ;;
  lint)
    # Ruff-Prüfung (Konfiguration in ruff.toml); Zusatzargumente gehen an `ruff check`,
    # z. B.: tooling/docker.sh lint --fix
    ensure_deps
    shift
    py_run ruff check "$@"
    ;;
  assets)
    # Chart.js in der Version aus package-lock.json holen; mit --check nur vergleichen
    ensure_deps
    shift
    py_run python tooling/sync_assets.py "$@"
    ;;
  runserver)
    # Entwicklungsserver mit DEBUG auf http://localhost:<port> (Standard 8000), eigene SQLite-DB
    # (Standard für alle Kommandos: /data/gartenberg.db = .docker-cache/data, getrennt von `demo`).
    # Einmalig vorher: tooling/docker.sh manage migrate (und createsuperuser).
    ensure_deps
    PORT="${2:-8000}"
    EXTRA_ARGS=(-p "127.0.0.1:${PORT}:${PORT}" --name "gartenberg-runserver-${PORT}")
    JUNTAGRICO_DEBUG="${JUNTAGRICO_DEBUG:-True}" py_run python manage.py runserver "0.0.0.0:${PORT}"
    ;;
  e2e)
    # Playwright-E2E-Tests im eigenen Compose-Stack (e2e/compose-e2e.yml) samt MailHog.
    cd "${PROJECT_ROOT}/e2e"
    # Image-Tag (Browser) und Python-Paket aus derselben Quelle: e2e/requirements.txt
    PLAYWRIGHT_VERSION="$(sed -n 's/^playwright==\([0-9.]*\).*/\1/p' requirements.txt)"
    [ -n "${PLAYWRIGHT_VERSION}" ] || { echo "playwright==x.y.z fehlt in e2e/requirements.txt" >&2; exit 1; }
    export PLAYWRIGHT_VERSION
    status=0
    docker compose -f compose-e2e.yml up --build --force-recreate --exit-code-from playwright --abort-on-container-exit || status=$?
    docker compose -f compose-e2e.yml down -v >/dev/null 2>&1 || true
    exit "${status}"
    ;;
  ref-src)
    # Quellcode der juntagrico-Pakete aus requirements.txt im Stand des Release-Tags von GitHub nach
    # .reference-src/<paket>/ klonen (gitignored, nur zum Nachlesen, siehe AGENTS.md).
    # Läuft auf dem Host, weil es das angemeldete gh braucht.
    target="${PROJECT_ROOT}/.reference-src"
    mkdir -p "${target}"
    wanted=()
    while read -r name version; do
      wanted+=("${name}")
      dest="${target}/${name}"
      if [ "$(cat "${dest}/.version" 2>/dev/null)" = "${version}" ]; then
        echo "${name} ${version}: aktuell"
        continue
      fi
      rm -rf "${dest}"
      for tag in "${version}" "v${version}"; do
        if gh repo clone "juntagrico/${name}" "${dest}" -- --quiet --depth 1 --branch "${tag}" 2>/dev/null; then
          rm -rf "${dest}/.git"
          echo "${version}" > "${dest}/.version"
          echo "${name} ${version}: geladen (Tag ${tag})"
          continue 2
        fi
      done
      echo "${name} ${version}: kein Tag auf GitHub gefunden" >&2
      exit 1
    done < <(sed -nE 's/^(juntagrico[A-Za-z0-9._-]*)==([^[:space:]#;]+).*/\1 \2/p' "${PROJECT_ROOT}/requirements.txt")
    # Pakete, die nicht mehr in requirements.txt stehen, entfernen
    for old in "${target}"/*/; do
      [ -d "${old}" ] || continue
      name="$(basename "${old}")"
      if [[ " ${wanted[*]} " != *" ${name} "* ]]; then
        rm -rf "${old}"
        echo "${name}: entfernt"
      fi
    done
    ;;
  demo)
    # Instanz mit Demodaten (Dockerfile: Migration, generate_testdata, Benutzer test/test) samt
    # MailHog im Hintergrund starten; Stand der Daten ist der des Image-Builds.
    cd "${PROJECT_ROOT}"
    docker compose up --build -d
    echo ""
    echo "GartenBerg: http://localhost:8000 (Benutzer test / Passwort test)"
    echo "MailHog:    http://localhost:8025"
    echo "Stoppen:    $0 demo-stop"
    ;;
  dump-download)
    # Neuesten Produktionsdump (Datumsordner mit *.bak, Klartext-SQL) per ssh von cyon nach dump/dump.sql
    # holen (gitignored). Braucht ssh und läuft deshalb auf dem Host, nicht in der nono-Sandbox.
    REMOTE_DIR="/home/uhlmech/bak/juntagrico"
    mkdir -p "${PROJECT_ROOT}/dump"
    latest="$(ssh cyon "ls -1d ${REMOTE_DIR}/*/ | sort | tail -1")"
    file="$(ssh cyon "ls -1 ${latest}*.bak | tail -1")"
    [ -n "${file}" ] || { echo "Kein Dump in ${REMOTE_DIR} gefunden" >&2; exit 1; }
    echo ">> Lade ${file}"
    scp -q "cyon:${file}" "${PROJECT_ROOT}/dump/dump.sql.tmp"
    mv "${PROJECT_ROOT}/dump/dump.sql.tmp" "${PROJECT_ROOT}/dump/dump.sql"
    basename "$(dirname "${file}")" > "${PROJECT_ROOT}/dump/.dump-date"
    echo ">> dump/dump.sql (Stand $(cat "${PROJECT_ROOT}/dump/.dump-date"))"
    ;;
  dump-up)
    # Produktionsstand lokal starten: Postgres mit dump/dump.sql + Anwendung + MailHog (tooling/compose-dump.yml).
    # Ohne vorhandenen Dump wird zuerst dump-download ausgeführt. Jeder Start importiert den Dump frisch.
    [ -f "${PROJECT_ROOT}/dump/dump.sql" ] || "$0" dump-download
    ensure_deps
    echo ">> Dump-Stand: $(cat "${PROJECT_ROOT}/dump/.dump-date" 2>/dev/null || echo unbekannt)"
    export HOST_UID="$(id -u)" HOST_GID="$(id -g)"
    docker compose -f "${PROJECT_ROOT}/tooling/compose-dump.yml" -p gartenberg-dump down -v >/dev/null 2>&1 || true
    docker compose -f "${PROJECT_ROOT}/tooling/compose-dump.yml" -p gartenberg-dump up -d --wait
    echo ""
    echo "GartenBerg (Produktionsdaten): http://localhost:8000 (Login mit einem Produktionsbenutzer)"
    echo "MailHog:  http://localhost:8025"
    echo "Logs:     docker compose -f tooling/compose-dump.yml -p gartenberg-dump logs -f app"
    echo "Stoppen:  $0 dump-stop"
    ;;
  dump-stop)
    export HOST_UID="$(id -u)" HOST_GID="$(id -g)"
    docker compose -f "${PROJECT_ROOT}/tooling/compose-dump.yml" -p gartenberg-dump down -v
    ;;
  demo-stop)
    cd "${PROJECT_ROOT}"
    docker compose down
    ;;
  *)
    echo "Usage: $0 {test|manage <django-command> [args...]|install|python|pip|ruff|bash|lint|assets [--check]|runserver [port]|e2e|ref-src|demo|demo-stop|dump-download|dump-up|dump-stop}"
    echo ""
    echo "Examples:"
    echo "  $0 test"
    echo "  $0 lint"
    echo "  $0 manage makemigrations gartenberg"
    echo "  $0 manage migrate"
    echo "  $0 manage showmigrations"
    echo "  $0 e2e"
    echo "  $0 ref-src"
    echo "  $0 demo"
    echo "  $0 dump-download && $0 dump-up"
    exit 1
    ;;
esac
