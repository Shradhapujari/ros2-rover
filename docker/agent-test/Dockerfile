# syntax=docker/dockerfile:1
#
# A micro-ROS client that runs on Linux, for testing the agent without an
# ESP32 (docker/test_agent.sh). It is micro-ROS's own demo programs built for
# micro_ros_setup's "host" platform: the same client stack as the firmware
# (rclc on rmw_microxrcedds), talking to the agent over UDP.
#
#   docker build -t ros2-rover:agent-test docker/agent-test

FROM microros/base:jazzy@sha256:2547f50691332946f6fb80a23bd093436c92da1db0ea612dfb86062bf0bb15f6
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
WORKDIR /uros_ws
# create_firmware_ws.sh runs rosdep, which needs the apt lists.
# hadolint ignore=SC1091
RUN source "/opt/ros/${ROS_DISTRO}/setup.bash" \
 && source install/local_setup.bash \
 && apt-get update \
 && ros2 run micro_ros_setup create_firmware_ws.sh host \
 && ros2 run micro_ros_setup build_firmware.sh \
 && rm -rf build log /var/lib/apt/lists/*
# The base image selects Fast DDS; with it the demos would skip the agent and
# talk DDS directly, so a test would pass with no agent running.
ENV RMW_IMPLEMENTATION=rmw_microxrcedds
COPY entrypoint.sh /agent-test-entrypoint.sh
ENTRYPOINT ["/agent-test-entrypoint.sh"]
CMD ["ros2", "run", "micro_ros_demos_rclc", "ping_pong"]
