#!/usr/bin/env bash
# Run a command in the dev image with this repo mounted at /ws.
#   docker/run.sh                            interactive shell
#   docker/run.sh docker/build_and_test.sh   build and test, as CI does
# ROVER_IMAGE picks another image (default ros2-rover:dev).
# ROVER_NET=host puts the container on the host's network, so ROS 2 nodes on
# other machines (the Pi) can reach it; it then also shares the host's IPC,
# because Fast DDS uses shared memory between containers on one host.
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
image="${ROVER_IMAGE:-ros2-rover:dev}"
flags=()
if [ -t 0 ] && [ -t 1 ]; then
  flags+=(-it)
fi
case "${ROVER_NET:-}" in
  '') ;;
  host) flags+=(--net=host --ipc=host) ;;
  *)
    echo "run.sh: ROVER_NET must be empty or host, not '${ROVER_NET}'" >&2
    exit 2
    ;;
esac
# The ${arr[@]+...} form keeps an empty array safe under set -u on bash 3.2 (macOS).
exec docker run --rm ${flags[@]+"${flags[@]}"} \
  -v "${repo}:/ws" -w /ws "${image}" "${@:-bash}"
