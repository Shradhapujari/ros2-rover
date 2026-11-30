#!/usr/bin/env bash
# Build and test every package in src/. Runs inside ros2-rover:dev, in CI and
# locally (docker/run.sh docker/build_and_test.sh). Exits non-zero on any
# build error or failing test.
set -eo pipefail
cd "$(dirname "$0")/.."
# ROS setup scripts read unset variables, so no set -u here.
# shellcheck disable=SC1090
source "/opt/ros/${ROS_DISTRO}/setup.bash"
colcon build --base-paths src --event-handlers console_cohesion+
colcon test --base-paths src --event-handlers console_cohesion+
colcon test-result --verbose
