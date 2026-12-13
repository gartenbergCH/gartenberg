#!/usr/bin/env bash
set -euo pipefail

CMD="${1:-}"
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

CURRENT_USER="$(id -u):$(id -g)"
PYTHON_USER_ARGS=(--user "${CURRENT_USER}" -e HOME=/tmp)

case "$CMD" in
  test)
    docker run --rm -i \
      "${PYTHON_USER_ARGS[@]}" \
      -v "${PROJECT_ROOT}:/opt" \
      -w /opt \
      -e JUNTAGRICO_SECRET_KEY=dummy \
      -e PIP_DISABLE_PIP_VERSION_CHECK=1 \
      -e PATH=/tmp/.local/bin:/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin \
      python:3.11 \
      sh -c "pip install --quiet -r requirements.txt && python manage.py test gartenberg"
    ;;
  manage)
    # Run any Django management command, e.g.: ./tooling/docker.sh manage makemigrations gartenberg
    docker run --rm -i \
      "${PYTHON_USER_ARGS[@]}" \
      -v "${PROJECT_ROOT}:/opt" \
      -w /opt \
      -e JUNTAGRICO_SECRET_KEY=dummy \
      -e PIP_DISABLE_PIP_VERSION_CHECK=1 \
      -e PATH=/tmp/.local/bin:/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin \
      python:3.11 \
      sh -c "pip install --quiet -r requirements.txt && python manage.py ${*:2}"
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
  demo-stop)
    cd "${PROJECT_ROOT}"
    docker compose down
    ;;
  *)
    echo "Usage: $0 {test|manage <django-command> [args...]|e2e|ref-src|demo|demo-stop}"
    echo ""
    echo "Examples:"
    echo "  $0 test"
    echo "  $0 manage makemigrations gartenberg"
    echo "  $0 manage migrate"
    echo "  $0 manage showmigrations"
    echo "  $0 e2e"
    echo "  $0 ref-src"
    echo "  $0 demo"
    exit 1
    ;;
esac
