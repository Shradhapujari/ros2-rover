#!/usr/bin/env bash
# End-to-end test of the micro-ROS agent without an ESP32.
#
# Starts the agent with docker/agent.sh (UDP, port 8888), runs micro-ROS's
# ping_pong demo client against it (docker/agent-test), and checks from the
# dev image that
#   1. the client's pings reach ROS 2 on /microROS/ping (ESP32 to ROS 2), and
#   2. a ping sent from ROS 2 is answered on /microROS/pong (both ways).
# Then it stops the agent and checks that no more pings arrive, which shows
# the data went through the agent.
#
# Needs ros2-rover:dev (ROVER_IMAGE overrides it) and a Linux Docker host
# (colima or Docker Desktop on macOS is fine). Port 8888 must be free.
# Exits 0 when every check passes.
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
dev_image="${ROVER_IMAGE:-ros2-rover:dev}"
client_image=ros2-rover:agent-test
agent=rover-agent-test
client=rover-agent-test-client
agent_log="$(mktemp)"

cleanup() {
  docker rm -f "${agent}" "${client}" >/dev/null 2>&1 || true
  rm -f "${agent_log}"
}
trap cleanup EXIT

# Run a command in the dev image on the host network, as a ROS 2 node on the
# laptop or the Pi would.
ros() { docker run --rm --net=host "${dev_image}" bash -c "$1"; }

echo '== building the test client image'
docker build -q -t "${client_image}" "${repo}/docker/agent-test" >/dev/null

echo '== starting the agent'
ROVER_AGENT_NAME="${agent}" "${repo}/docker/agent.sh" udp 8888 -- -v4 >"${agent_log}" 2>&1 &
for _ in $(seq 1 40); do
  grep -q 'running' "${agent_log}" && break
  sleep 0.5
done
if ! grep -q 'running' "${agent_log}"; then
  echo 'FAIL: the agent did not start' >&2
  cat "${agent_log}" >&2
  exit 1
fi

echo '== starting the micro-ROS client (ping_pong)'
docker run -d --rm --net=host --name "${client}" "${client_image}" >/dev/null

echo '== check 1: client pings reach ROS 2'
if ! ros 'timeout 30 ros2 topic echo --once /microROS/ping std_msgs/msg/Header' >/dev/null; then
  echo 'FAIL: no /microROS/ping from the client within 30 s' >&2
  exit 1
fi
echo 'ok'

echo '== check 2: a ping from ROS 2 is answered on /microROS/pong'
# Single quotes on purpose: the script expands inside the container.
# shellcheck disable=SC2016
if ! ros '
  timeout 30 ros2 topic echo --once --field frame_id /microROS/pong std_msgs/msg/Header >/tmp/pong &
  echo_pid=$!
  for _ in $(seq 1 10); do
    kill -0 "${echo_pid}" 2>/dev/null || break
    timeout 5 ros2 topic pub --once /microROS/ping std_msgs/msg/Header "{frame_id: rover_agent_test}" >/dev/null || true
    sleep 1
  done
  wait "${echo_pid}" && grep -q rover_agent_test /tmp/pong'; then
  echo 'FAIL: no pong for the ping sent from ROS 2' >&2
  exit 1
fi
echo 'ok'

echo '== check 3: with the agent stopped, no pings arrive'
docker stop "${agent}" >/dev/null
# The client pings every 5 s, so 12 s covers two pings.
if ros 'timeout 12 ros2 topic echo --once /microROS/ping std_msgs/msg/Header' >/dev/null; then
  echo 'FAIL: pings still arrive with the agent stopped' >&2
  exit 1
fi
echo 'ok'

echo 'PASS: the micro-ROS agent carries data both ways'
