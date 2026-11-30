#!/usr/bin/env bash
# A desktop inside the dev container that a browser on the host shows through
# noVNC, so RViz and the Gazebo window work without an X server on the host
# (macOS included). OpenGL runs on the CPU (Mesa llvmpipe). Installed in the
# dev image as rover-desktop.
#
#   rover-desktop [COMMAND...]   start the desktop, then run COMMAND (default bash)
#
# Then open http://localhost:6080/vnc.html on the host. ROVER_GUI=1 docker/run.sh
# publishes the port; with plain docker run, add -p 127.0.0.1:6080:6080.
#   ROVER_GUI_PORT    noVNC port (default 6080)
#   ROVER_GUI_LISTEN  address noVNC listens on (default 0.0.0.0, which is only
#                     the container's own network unless it runs with --net=host)
#   ROVER_GUI_SIZE    screen size at start (default 1600x900)
set -euo pipefail

port="${ROVER_GUI_PORT:-6080}"
listen="${ROVER_GUI_LISTEN:-0.0.0.0}"
size="${ROVER_GUI_SIZE:-1600x900}"
display=:1
vnc_port=5901
log=/tmp/rover-desktop
mkdir -p "${log}"

export DISPLAY="${display}"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp/runtime-${USER:-root}}"
[ -d "${XDG_RUNTIME_DIR}" ] || mkdir -m 700 "${XDG_RUNTIME_DIR}"

# The VNC server takes connections only from inside the container and has no
# password. The one way in is noVNC, which run.sh publishes on the host's
# 127.0.0.1 only.
Xvnc "${display}" -geometry "${size}" -depth 24 -localhost yes \
  -SecurityTypes None -rfbport "${vnc_port}" -AlwaysShared \
  >"${log}/xvnc.log" 2>&1 &
for _ in $(seq 1 50); do
  [ -S "/tmp/.X11-unix/X${display#:}" ] && break
  sleep 0.1
done
if ! [ -S "/tmp/.X11-unix/X${display#:}" ]; then
  echo "rover-desktop: the X server did not start; see ${log}/xvnc.log" >&2
  exit 1
fi

# Right-click the desktop for a terminal.
openbox >"${log}/openbox.log" 2>&1 &
websockify --web /usr/share/novnc "${listen}:${port}" "localhost:${vnc_port}" \
  >"${log}/websockify.log" 2>&1 &

echo "Desktop: open http://localhost:${port}/vnc.html?autoconnect=1&resize=remote"
exec "${@:-bash}"
