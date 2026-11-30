#!/usr/bin/env bash
# Run a command in the dev image with this repo mounted at /ws.
#   docker/run.sh                            interactive shell
#   docker/run.sh docker/build_and_test.sh   build and test, as CI does
# ROVER_IMAGE picks another image (default ros2-rover:dev).
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
image="${ROVER_IMAGE:-ros2-rover:dev}"
tty_flags=()
if [ -t 0 ] && [ -t 1 ]; then
  tty_flags=(-it)
fi
# The ${arr[@]+...} form keeps an empty array safe under set -u on bash 3.2 (macOS).
exec docker run --rm ${tty_flags[@]+"${tty_flags[@]}"} \
  -v "${repo}:/ws" -w /ws "${image}" "${@:-bash}"
