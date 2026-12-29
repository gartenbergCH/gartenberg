#!/usr/bin/env python3
"""Holt die im Repo abgelegten Browser-Bibliotheken in der Version aus package-lock.json.

Dependabot pflegt nur die Version; die Datei liegt im Repo, damit Hosting, Tests und Entwicklungsserver ohne Node
auskommen. Mit --check wird nur verglichen (Exit-Code 1 bei Abweichung).
"""
import base64
import hashlib
import io
import json
import re
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / 'gartenberg/static/gartenberg/external'
# Paket -> (Datei im Paket, Ablageort)
ASSETS = {
    'chart.js': ('package/dist/chart.umd.min.js', STATIC / 'chart.js/chart.umd.min.js'),
}


def download(package):
    """Inhalt des Pakets, geprüft gegen die Prüfsumme aus package-lock.json."""
    with urllib.request.urlopen(package['resolved'], timeout=30) as response:
        content = response.read()
    algorithm, expected = package['integrity'].split('-', 1)
    if algorithm != 'sha512' or base64.b64encode(hashlib.sha512(content).digest()).decode() != expected:
        sys.exit(f'Prüfsumme stimmt nicht: {package["resolved"]}')
    return content


def extract(archive, member):
    with tarfile.open(fileobj=io.BytesIO(archive), mode='r:gz') as tar:
        content = tar.extractfile(member).read()
    # Die Source Map wird nicht abgelegt; collectstatic bricht bei einem Verweis auf eine fehlende Datei ab
    return re.sub(rb'\n?//# sourceMappingURL=\S+\s*$', b'\n', content)


def main():
    check = sys.argv[1:] == ['--check']
    if sys.argv[1:] and not check:
        sys.exit('Aufruf: sync_assets.py [--check]')
    packages = json.loads((ROOT / 'package-lock.json').read_text())['packages']
    outdated = []
    for name, (member, target) in ASSETS.items():
        package = packages[f'node_modules/{name}']
        content = extract(download(package), member)
        if target.exists() and target.read_bytes() == content:
            print(f'{name} {package["version"]}: aktuell')
        elif check:
            outdated.append(f'{name} {package["version"]}')
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            print(f'{name} {package["version"]}: aktualisiert')
    if outdated:
        sys.exit(f'Datei passt nicht zu package-lock.json: {", ".join(outdated)}. Bitte tooling/docker.sh assets ausführen.')


if __name__ == '__main__':
    main()
