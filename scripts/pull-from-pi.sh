#!/usr/bin/env bash
# Holt den aktuellen Stand vom Raspberry Pi ins Repository (z. B. nach Änderungen direkt auf dem Pi).
# Die Companion-Konfiguration wird separat mit scripts/export-companion.sh geholt (ohne Zugangsdaten).
set -euo pipefail
PI="${PI:-svenguthe@192.168.2.208}"
KEY="${KEY:-$HOME/.ssh/id_ed25519_qlcpi}"
E="ssh -i $KEY"
cd "$(dirname "$0")/.."
R=(rsync -rltiO -e "$E")
"${R[@]}" "$PI":'QLC+/Fest.qxw' pi-home/QLC+/
"${R[@]}" --exclude '*.companionconfig' --exclude __pycache__ "$PI":'QLC+/generator/' pi-home/QLC+/generator/
"${R[@]}" "$PI":'QLC+/visualizer/' pi-home/QLC+/visualizer/
"${R[@]}" "$PI":'QLC+/timer/sounds.mp3' "$PI":'QLC+/timer/audio' pi-home/QLC+/timer/
"${R[@]}" "$PI":'bin/qlcplus-start.sh' "$PI":'bin/wayvnc-view.sh' pi-home/bin/
"${R[@]}" "$PI":'.config/systemd/user/bass-pump.service' "$PI":'.config/systemd/user/dmx-stream.service' \
  "$PI":'.config/systemd/user/game-timer.service' pi-home/.config/systemd/user/
"${R[@]}" "$PI":'.config/autostart/qlcplus.desktop' "$PI":'.config/autostart/wayvnc-view.desktop' pi-home/.config/autostart/
"${R[@]}" "$PI":'.config/wayvnc-view/config' pi-home/.config/wayvnc-view/
"${R[@]}" "$PI":/etc/systemd/system/novnc.service "$PI":/etc/systemd/system/zelt-visualizer.service pi-system/etc/systemd/system/
git status --short
