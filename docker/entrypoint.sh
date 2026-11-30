#!/usr/bin/env bash
# Source ROS and, when it has been built, the workspace in /ws, then run the
# command (default: bash).
set -e
# shellcheck disable=SC1090
source "/opt/ros/${ROS_DISTRO}/setup.bash"
if [ -f /ws/install/setup.bash ]; then
  # shellcheck disable=SC1091
  source /ws/install/setup.bash
fi
exec "$@"
