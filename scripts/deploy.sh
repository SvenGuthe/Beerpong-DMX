#!/usr/bin/env bash
# Rollt das Repository auf den Raspberry Pi aus (pi-home/ -> Home-Verzeichnis des Pi-Benutzers) und startet die
# Hilfsdienste neu. Es wird nichts auf dem Pi gelöscht.
#   scripts/deploy.sh               ausrollen + bass-pump, dmx-stream, game-timer neu starten
#   scripts/deploy.sh --dry-run     nur anzeigen, was sich ändern würde
#   scripts/deploy.sh --qlc         zusätzlich QLC+ neu starten (nötig nach einer neuen Fest.qxw)
# Umgebung: PI=benutzer@host (Standard svenguthe@192.168.2.208), KEY=SSH-Schlüssel (Standard ~/.ssh/id_ed25519_qlcpi)
set -euo pipefail
PI="${PI:-svenguthe@192.168.2.208}"
KEY="${KEY:-$HOME/.ssh/id_ed25519_qlcpi}"
SSH=(ssh -i "$KEY")
DRY=0 QLC=0
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY=1 ;;
    --qlc) QLC=1 ;;
    *) echo "unbekannte Option: $arg" >&2; exit 2 ;;
  esac
done
cd "$(dirname "$0")/.."

opts=(-rltiO --exclude .DS_Store)
[ "$DRY" = 1 ] && opts+=(--dry-run)
rsync "${opts[@]}" -e "${SSH[*]}" pi-home/ "$PI":
[ "$DRY" = 1 ] && { echo "(dry run – nichts geändert)"; exit 0; }

"${SSH[@]}" "$PI" 'systemctl --user daemon-reload && systemctl --user restart bass-pump dmx-stream game-timer && systemctl --user --no-pager is-active bass-pump dmx-stream game-timer'
if [ "$QLC" = 1 ]; then
  "${SSH[@]}" "$PI" 'pid=$(pgrep -x qlcplus5 || true); [ -n "$pid" ] && kill $pid && sleep 3
    export WAYLAND_DISPLAY=wayland-0 XDG_RUNTIME_DIR=/run/user/$(id -u) DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus
    setsid -f ~/bin/qlcplus-start.sh >/dev/null 2>&1; echo "QLC+ startet neu (ca. 20 s)"'
fi
echo "Systemdienste in pi-system/ werden nicht automatisch kopiert (siehe docs/installation.md)."
