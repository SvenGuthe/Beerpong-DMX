#!/bin/bash
# Startet QLC+ 5 mit Web-Oberflaeche (Port 9999) und dem Fest-Workspace.
# Die Pi-4-GPU kann offiziell nur OpenGL 3.1; QLC+ 5 verlangt 3.3 Core.
# Mit dem Mesa-Override laeuft die Oberflaeche inkl. 3D-Ansicht (experimentell).
# Bei Grafikproblemen QLC_3D=0 setzen, dann startet QLC+ mit --no3d (nur 2D-Ansicht).
QLC_3D="${QLC_3D:-1}"
WORKSPACE="$HOME/QLC+/Fest.qxw"

ARGS=(--web)
if [ "$QLC_3D" = "1" ]; then
  export MESA_GL_VERSION_OVERRIDE=3.3 MESA_GLSL_VERSION_OVERRIDE=330
else
  ARGS+=(--no3d)
fi
[ -f "$WORKSPACE" ] && ARGS+=(--open "$WORKSPACE")

sleep 5
# The input gain of the Behringer UCA222 line-in is set automatically by the bass-pump service.

exec qlcplus5 "${ARGS[@]}"
