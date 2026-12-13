#!/usr/bin/env bash
# Exportiert die aktuelle Companion-Konfiguration nach companion/fest.companionconfig und entfernt dabei die
# Spotify-Zugangsdaten (Client-ID/Secret, Tokens, Geräte-ID). Ein ungefilterter Export darf nie ins Repository.
set -euo pipefail
HOST="${COMPANION:-http://192.168.2.208:8000}"
cd "$(dirname "$0")/.."
tmp=$(mktemp); trap 'rm -f "$tmp"' EXIT
curl -fsS "$HOST/int/export/full?format=json" -o "$tmp"
python3 scripts/sanitize-companion.py "$tmp" companion/fest.companionconfig
