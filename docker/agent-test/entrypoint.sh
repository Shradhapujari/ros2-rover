#!/usr/bin/env bash
# Source ROS 2 and the micro-ROS client workspace, then run the command.
set -eo pipefail
# shellcheck disable=SC1090
source "/opt/ros/${ROS_DISTRO}/setup.bash"
# shellcheck disable=SC1091
source /uros_ws/install/local_setup.bash
exec "$@"
