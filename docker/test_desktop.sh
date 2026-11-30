#!/usr/bin/env bash
# Check the dev image's desktop (rover-desktop) through docker/run.sh:
#   1. the noVNC page answers on the host's 127.0.0.1, and only there;
#   2. the desktop has OpenGL 3.3 or newer, which Gazebo's renderer needs.
# Needs the dev image: docker build --target dev -t ros2-rover:dev .
# ROVER_IMAGE picks another image; the test uses port 16080 unless
# ROVER_GUI_PORT says otherwise, so it can run beside a desktop on 6080.
set -euo pipefail
cd "$(dirname "$0")/.."
port="${ROVER_GUI_PORT:-16080}"
image="${ROVER_IMAGE:-ros2-rover:dev}"

fail() {
  echo "FAIL: $*" >&2
  exit 1
}
container=''
cleanup() {
  [ -z "${container}" ] || docker rm -f "${container}" >/dev/null 2>&1 || true
}
trap cleanup EXIT

docker image inspect "${image}" >/dev/null 2>&1 ||
  fail "no image ${image}; build it with docker build --target dev -t ${image} ."
if docker ps -q --filter "publish=${port}" | grep -q .; then
  fail "port ${port} is in use by another container"
fi

ROVER_GUI=1 ROVER_GUI_PORT="${port}" ROVER_IMAGE="${image}" \
  docker/run.sh sleep 300 </dev/null >/dev/null 2>&1 &
for _ in $(seq 1 100); do
  container="$(docker ps -q --filter "publish=${port}")"
  [ -n "${container}" ] && break
  sleep 0.2
done
[ -n "${container}" ] || fail 'the desktop container did not start'

code=000
for _ in $(seq 1 50); do
  code="$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:${port}/vnc.html" || true)"
  [ "${code}" = 200 ] && break
  sleep 0.2
done
[ "${code}" = 200 ] || fail "noVNC page: HTTP ${code}"
echo "ok: noVNC page answers on 127.0.0.1:${port}"

bindings="$(docker port "${container}" "${port}/tcp")"
if grep -qv '^127\.0\.0\.1:' <<<"${bindings}"; then
  fail "port published beyond 127.0.0.1: ${bindings}"
fi
echo "ok: published on 127.0.0.1 only (${bindings//$'\n'/, })"

glx="$(docker exec -e DISPLAY=:1 "${container}" glxinfo -B 2>&1)" ||
  fail "glxinfo failed: ${glx}"
version="$(sed -n 's/.*core profile version string: \([0-9]*\.[0-9]*\).*/\1/p' <<<"${glx}")"
renderer="$(sed -n 's/.*OpenGL renderer string: //p' <<<"${glx}")"
[ -n "${version}" ] || fail "no OpenGL core profile: ${glx}"
major="${version%.*}"
minor="${version#*.}"
if [ "${major}" -lt 3 ] || { [ "${major}" -eq 3 ] && [ "${minor}" -lt 3 ]; }; then
  fail "OpenGL ${version} is older than the 3.3 Gazebo needs"
fi
echo "ok: OpenGL ${version} core profile (${renderer})"
echo 'PASS'
