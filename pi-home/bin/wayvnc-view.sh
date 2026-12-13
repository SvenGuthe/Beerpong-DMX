#!/bin/bash
# View-only copy of the desktop for noVNC (http://<pi>:6080/vnc.html); input is disabled.
sleep 3
exec wayvnc --config="$HOME/.config/wayvnc-view/config" --disable-input --max-fps=15 \
  --socket="$XDG_RUNTIME_DIR/wayvnc-view.sock" 127.0.0.1 5901
