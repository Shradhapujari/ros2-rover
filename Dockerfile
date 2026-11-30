# syntax=docker/dockerfile:1
#
# ros2-rover images (see docs/decisions.md, "Docker image").
#   robot  What runs on the Raspberry Pi: Jazzy, Nav2, slam_toolbox, twist_mux,
#          the lidar driver and this workspace, built. No Gazebo.
#   dev    The robot packages plus Gazebo Harmonic and RViz. Laptops and CI use
#          it with the repo mounted at /ws (see docker/run.sh). rover-desktop
#          (docker/desktop.sh) shows RViz and Gazebo in a browser on the host.
#
#   docker build --target dev   -t ros2-rover:dev   .
#   docker build --target robot -t ros2-rover:robot .

ARG ROS_DISTRO=jazzy
# Packages under src/ that only make sense in simulation. The robot image
# neither installs their dependencies nor builds them. Directory name must
# match the package name.
ARG SIM_ONLY_PACKAGES="rover_gazebo"
# rosdep keys the robot image skips: tools for a screen, which the Pi has
# none of. The dev image installs them.
ARG ROBOT_SKIP_KEYS="rviz2 joint_state_publisher joint_state_publisher_gui"

FROM ros:${ROS_DISTRO}-ros-base AS robot-base
ARG ROS_DISTRO
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ENV DEBIAN_FRONTEND=noninteractive
# The stack every workstream uses; package.xml files add the rest below.
# Not version-pinned: the ROS apt repo keeps only the latest version of each
# package, so a pin breaks the build as soon as a package is updated.
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends \
      ros-${ROS_DISTRO}-navigation2 \
      ros-${ROS_DISTRO}-slam-toolbox \
      ros-${ROS_DISTRO}-twist-mux \
      ros-${ROS_DISTRO}-teleop-twist-keyboard \
      ros-${ROS_DISTRO}-robot-state-publisher \
      ros-${ROS_DISTRO}-xacro \
      ros-${ROS_DISTRO}-rplidar-ros \
      ros-${ROS_DISTRO}-rmw-cyclonedds-cpp \
    && rm -rf /var/lib/apt/lists/*

# Collect only the package.xml files, so the rosdep layers are rebuilt only
# when a package's dependencies change, not on every source edit.
FROM robot-base AS manifests
ARG SIM_ONLY_PACKAGES
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
COPY . /tmp/ctx
WORKDIR /tmp/ctx
RUN mkdir -p src /tmp/manifests/all/src /tmp/manifests/robot/src \
 && find src -name package.xml | while read -r manifest; do \
      cp --parents "${manifest}" /tmp/manifests/all; \
      pkg="$(basename "$(dirname "${manifest}")")"; \
      case " ${SIM_ONLY_PACKAGES} " in \
        *" ${pkg} "*) ;; \
        *) cp --parents "${manifest}" /tmp/manifests/robot ;; \
      esac; \
    done

FROM robot-base AS robot-deps
ARG ROS_DISTRO
ARG ROBOT_SKIP_KEYS
COPY --from=manifests /tmp/manifests/robot /tmp/manifests
# Build and run dependencies only: the robot image builds without tests, so
# test dependencies are left out, and so are ROBOT_SKIP_KEYS. The dev stage,
# which starts from here, installs everything.
RUN apt-get update \
 && rosdep update --rosdistro "${ROS_DISTRO}" \
 && rosdep install --from-paths /tmp/manifests/src --ignore-src -y --rosdistro "${ROS_DISTRO}" \
      --dependency-types build --dependency-types buildtool \
      --dependency-types build_export --dependency-types buildtool_export \
      --dependency-types exec --skip-keys "${ROBOT_SKIP_KEYS}" \
 && rm -rf /var/lib/apt/lists/* /tmp/manifests
COPY docker/entrypoint.sh /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
CMD ["bash"]

FROM robot-deps AS robot
ARG ROS_DISTRO
ARG SIM_ONLY_PACKAGES
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
WORKDIR /ws
COPY --from=manifests /tmp/ctx/src /ws/src
# SIM_ONLY_PACKAGES is unquoted on purpose: one argument per package.
# hadolint ignore=SC2086
RUN source "/opt/ros/${ROS_DISTRO}/setup.bash" \
 && colcon build --base-paths src --packages-skip ${SIM_ONLY_PACKAGES} \
      --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF \
 && rm -rf build log

FROM robot-deps AS dev
ARG ROS_DISTRO
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends \
      ros-${ROS_DISTRO}-ros-gz \
      ros-${ROS_DISTRO}-nav2-bringup \
      ros-${ROS_DISTRO}-rviz2 \
      ros-${ROS_DISTRO}-joint-state-publisher \
    && rm -rf /var/lib/apt/lists/*
# A desktop for RViz and the Gazebo window, shown in a browser through noVNC:
# VNC server, noVNC, a window manager, a terminal, and glxinfo for checks.
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends \
      tigervnc-standalone-server \
      novnc \
      websockify \
      openbox \
      xterm \
      mesa-utils \
    && rm -rf /var/lib/apt/lists/*
COPY --from=manifests /tmp/manifests/all /tmp/manifests
RUN apt-get update \
 && rosdep install --from-paths /tmp/manifests/src --ignore-src -y --rosdistro "${ROS_DISTRO}" \
 && rm -rf /var/lib/apt/lists/* /tmp/manifests
COPY docker/desktop.sh /usr/local/bin/rover-desktop
WORKDIR /ws
