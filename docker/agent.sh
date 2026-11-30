#!/usr/bin/env bash
# Run the micro-ROS agent in Docker. The agent connects the ESP32's micro-ROS
# client (XRCE-DDS over USB serial or Wi-Fi UDP) to ROS 2, so the ESP32's
# topics show up like any other node's.
#
#   docker/agent.sh serial DEVICE [BAUD]   ESP32 on USB, e.g. /dev/ttyUSB0
#   docker/agent.sh udp [PORT]             ESP32 on Wi-Fi (default port 8888)
#   docker/agent.sh udp -- -v6             options after "--" go to the agent
#   docker/agent.sh image                  print the pinned image (for docker pull)
#
# BAUD and PORT must match the firmware; without BAUD the agent uses its
# default, 115200. Needs a Linux host (the Pi or a Linux laptop): the container
# uses the host's network and serial device. Stop it with Ctrl-C.
# ROVER_AGENT_IMAGE and ROVER_AGENT_NAME override the image and container name.
set -euo pipefail

# The official image, pinned by digest so every machine runs the same agent
# (see docs/decisions.md, "micro-ROS agent").
image="${ROVER_AGENT_IMAGE:-microros/micro-ros-agent:jazzy@sha256:76b7a4382ea1d34f65027449c518335dea5641154bcaa62bfe84b1691eb33c53}"
name="${ROVER_AGENT_NAME:-rover-microros-agent}"

usage() {
  echo "usage: $0 serial DEVICE [BAUD] [-- AGENT_OPTIONS...]" >&2
  echo "       $0 udp [PORT] [-- AGENT_OPTIONS...]" >&2
  echo "       $0 image" >&2
  exit 2
}

if [ "${1:-}" = image ] && [ $# -eq 1 ]; then
  echo "${image}"
  exit 0
fi

# True if the next argument is a positional value, not "--" or nothing.
has_value() { [ $# -ge 1 ] && [ "$1" != "--" ]; }

[ $# -ge 1 ] || usage
transport="$1"
shift
# --net=host: the ESP32 reaches the agent on the host's address, and the agent
# talks DDS with ROS 2 nodes on the same network. --init forwards Ctrl-C and
# docker stop to the agent. The fixed name stops a second agent from starting.
docker_args=(--rm --init --name "${name}" --net=host)
case "${transport}" in
  serial)
    has_value "$@" || usage
    device="$1"
    shift
    docker_args+=(--device "${device}")
    agent_args=(serial --dev "${device}")
    if has_value "$@"; then
      agent_args+=(-b "$1")
      shift
    fi
    ;;
  udp)
    port=8888
    if has_value "$@"; then
      port="$1"
      shift
    fi
    agent_args=(udp4 --port "${port}")
    ;;
  *)
    usage
    ;;
esac
if [ $# -ge 1 ]; then
  [ "$1" = "--" ] || usage
  shift
  agent_args+=("$@")
fi
if [ -t 0 ] && [ -t 1 ]; then
  docker_args+=(-it)
fi
exec docker run "${docker_args[@]}" "${image}" "${agent_args[@]}"
