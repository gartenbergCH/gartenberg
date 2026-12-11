#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
# Image-Tag (Browser) und Python-Paket aus derselben Quelle: requirements.txt
PLAYWRIGHT_VERSION="$(sed -n 's/^playwright==\([0-9.]*\).*/\1/p' requirements.txt)"
[ -n "$PLAYWRIGHT_VERSION" ] || { echo "playwright==x.y.z fehlt in e2e/requirements.txt" >&2; exit 1; }
export PLAYWRIGHT_VERSION
docker compose -f compose-e2e.yml up --build --force-recreate --exit-code-from playwright --abort-on-container-exit
