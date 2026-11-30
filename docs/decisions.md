# Decisions

Dated entries for every design or evaluation decision. The lead (SP) owns this
file. An entry marked **Proposed** becomes **Accepted** when the lead merges
the PR that adds it, or is changed in that PR's review.

## 2026-11-29: Project scope is the cut-down version

**Accepted** (team kickoff). P3 covers URDF, Gazebo simulation, ESP32 motor
control, wheel odometry, slam_toolbox, Nav2 and CI. Face recognition and line
following are out of scope.

## 2026-11-29: ROS 2 Jazzy, Ubuntu 24.04, Gazebo Harmonic

**Proposed** by MM. Jazzy is the current ROS 2 LTS release and targets Ubuntu
24.04, which runs on the Raspberry Pi 5. Gazebo Harmonic is the Gazebo release
paired with Jazzy (`ros_gz` packages from apt). Everyone develops in the same
`ros:jazzy` based image so laptop, CI and Pi match.

## 2026-11-29: Repository layout

**Proposed** by MM. The repo root is the colcon workspace: ROS packages live
under `src/`, the ESP32 PlatformIO project under `firmware/` (outside `src/`,
so colcon never crawls the micro-ROS sources PlatformIO downloads). Build with
`colcon build --base-paths src`. Package names and owners are in
`.github/CODEOWNERS`.

## 2026-11-29: Linting, formatting and secret scanning

**Proposed** by MM (CI owner). pre-commit runs on every commit and in CI:
- Python: ruff for lint and format, in ROS 2 style (single quotes, 99
  columns). Packages do not add the `ament_flake8`, `ament_pep257` or
  `ament_copyright` tests that `ros2 pkg create` generates; delete them, so
  two linters never disagree.
- C and C++ (firmware): clang-format, Google style with 100 columns.
- Secrets: gitleaks on staged changes locally, and on the full git history
  in CI.
- Basic hygiene hooks: trailing whitespace, final newline, YAML and XML
  syntax, merge markers, private keys, files over 1 MB.

## 2026-11-30: Docker image

**Proposed** by MM (plan task MM-2). One `Dockerfile` with two targets, both
on `ros:jazzy-ros-base`:
- `robot`: Nav2, slam_toolbox, twist_mux, teleop, robot_state_publisher,
  xacro, the RPLIDAR driver and Cyclone DDS, plus this workspace built. This
  is what runs on the Pi. Packages listed in `SIM_ONLY_PACKAGES` (default
  `rover_gazebo`) are neither installed nor built here.
- `dev`: the robot packages plus Gazebo Harmonic (`ros_gz`), `nav2_bringup`
  and RViz; the repo is mounted at `/ws`. Laptops and CI use it.

Package dependencies come from each `package.xml` through rosdep at build
time. A stage copies only the `package.xml` files, so the rosdep layer is
rebuilt only when dependencies change. apt packages are not version-pinned
because the ROS apt repo keeps only the latest version of each package.

CI builds both images natively on GitHub's amd64 and arm64 runners (arm64
matches the Pi; arm64 runners are free for public repos), caches layers in
the GitHub Actions cache, and runs `docker/build_and_test.sh` inside `dev`.

## 2026-11-30: micro-ROS agent

**Proposed** by MM (plan task MM-4). The agent runs from the official
`microros/micro-ros-agent:jazzy` image, pinned by digest, started with
`docker/agent.sh serial DEVICE [BAUD]` or `docker/agent.sh udp [PORT]`.
Why not in our image: `micro_ros_agent` is not in the Jazzy apt repo, so it
would need a source build with micro_ros_setup in every image build; the
official image is published for amd64 and arm64. To update the agent, change
the digest in `docker/agent.sh` and run `docker/test_agent.sh`.

- The container uses the host network: the ESP32 reaches the agent at the
  host's address, and the agent talks DDS with ROS 2 nodes on that host,
  including ones in other containers.
- Baud rate and UDP port must match the firmware; L-1 settles them. The UDP
  default is 8888. Without BAUD the agent uses its own default, 115200.
- Linux hosts only (the Pi or a Linux laptop). On macOS, Docker runs
  containers in a Linux VM: USB serial is not passed through, and with the
  host network the agent listens on the VM's network, not the Mac's. Not
  tested with a real ESP32 there. `docker/test_agent.sh` works on macOS.
- `docker/test_agent.sh` checks the agent with micro-ROS's `ping_pong` demo
  built for Linux (`docker/agent-test/`): pings reach ROS 2, a ping from
  ROS 2 gets an answer, and nothing arrives once the agent stops.
- Found while testing, for MM-6: two ROS 2 containers that both use
  `--net=host` exchange no data unless they also share IPC (`--ipc=host`),
  because Fast DDS uses shared memory for peers on the same host. The agent
  image turns shared memory off for the agent, so this does not affect it.
  Containers on the default bridge network talk to each other and to the
  agent on the same machine.

## 2026-11-30: Raspberry Pi setup

**Proposed** by MM (plan task MM-3). The Pi runs Ubuntu Server 24.04 and
the `robot` image. `scripts/pi/setup.sh`, run once on a fresh install,
does the rest, and is safe to run again:
- Docker from Ubuntu's own packages (`docker.io`, `docker-buildx`), so no
  extra apt repository or key.
- Hostname from `.env`. cloud-init on Ubuntu's Pi images would restore the
  old name at boot, so the script tells it to keep the hostname. avahi
  makes the Pi reachable as `<hostname>.local`.
- Time sync with the stock systemd-timesyncd; `ROVER_NTP_SERVER` can point
  it at the laptop when the rover has no internet. ROS 2 compares
  timestamps across machines, and the Pi 5 has no RTC battery by default.
- Fixed device names `/dev/esp32` and `/dev/rplidar` from USB IDs in
  `.env`, because `/dev/ttyUSB*` numbers depend on plug-in order. The rules
  tag both devices for systemd, so services can follow them.
- It ends by building the `robot` image and running `ros2 doctor` in it.
- The micro-ROS agent runs as the systemd service `rover-microros-agent`
  (plan task MM-4), which calls `docker/agent.sh`. Over serial it is tied
  to the `/dev/esp32` device unit: it starts when the ESP32 is plugged in
  and stops when it is unplugged, so the container never keeps a device
  that has gone. With `ROVER_AGENT=udp` it starts at boot. It restarts the
  agent whenever it exits.

Tested in an Ubuntu 24.04 arm64 VM (Lima), not yet on a Pi: a fresh run,
a second run, a reboot (the hostname stays), and rejection of a bad
hostname or USB ID before anything changes. Agent service: in UDP mode it
runs, listens on 8888 and starts again after a reboot; in serial mode, with
a test udev rule that names one of the VM's serial ports `/dev/esp32`, udev
add and remove events start and stop it. Not tested with a real ESP32.

## 2026-11-30: Wi-Fi round-trip test tool

**Proposed** by MM (plan task MM-6). `rover_network` has two nodes:
`rtt_probe` sends numbered messages on `rtt/ping` at a fixed rate, and
`rtt_echo` on the other machine sends each one back on `rtt/pong`.
- Round-trip times use the probe's monotonic clock only, so the two clocks
  need not agree. A message not back within `drain_s` (default 2 s) after
  the last send counts as lost.
- `twist` is `geometry_msgs/TwistStamped`: a Twist plus a header that
  carries the sequence number, so slightly larger than a bare Twist.
  `scan` is `sensor_msgs/LaserScan` with `scan_points` ranges. The default
  of 720 is a placeholder until ZP-7 measures the real scan.
- QoS is reliable by default, or best_effort. With reliable QoS, DDS
  resends lost samples, so a bad link shows up as longer round trips more
  than as lost messages. L-2 should fix which one the protocol uses.
- The probe starts only once the echo is connected both ways, so discovery
  time does not count as loss.
- Results follow plan section 7.4. The `.json` has the commit, date,
  driver, notes and all parameters; `config` is null because the
  parameters are given on the command line.

## 2026-11-30: The robot image installs no test or screen dependencies

**Proposed** by MM (follow-up to MM-2). The robot image runs rosdep with
only the build and run dependency types, and skips the keys in
`ROBOT_SKIP_KEYS` (`rviz2`, `joint_state_publisher`,
`joint_state_publisher_gui`), because the Pi has no screen. It builds the
workspace with `-DBUILD_TESTING=OFF`, since the test dependencies are not
there. Packages declare their dependencies as usual; nobody has to split
`package.xml` files for the Pi.
- Found while reviewing ZP-1: `rover_description` correctly lists RViz,
  joint_state_publisher and `liburdfdom-tools`. Without this change, all
  three would be installed on the Pi.
- The dev image starts from the same stage but then installs every
  dependency of every package, so laptops and CI keep RViz and the tests.
- A launch file that starts RViz cannot run on the Pi. Bringup on the Pi
  uses launch files without it.

## 2026-11-30: RViz and Gazebo windows from the dev container

**Proposed** by MM (follow-up to MM-2). Sessions run on MM's Mac, where
Docker runs in a VM with no display. The dev image now has a desktop that
any browser on the host shows: `rover-desktop` starts a VNC server
(TigerVNC), the openbox window manager and noVNC, then runs the command.
`ROVER_GUI=1 docker/run.sh` uses it; the page is
`http://localhost:6080/vnc.html`.
- Why not XQuartz: its OpenGL goes through indirect GLX, which is limited
  to OpenGL 2.1. Gazebo's renderer (ogre2) needs 3.3. Not tried here.
  Foxglove would show topics but not the Gazebo window.
- OpenGL runs on the CPU (Mesa llvmpipe, 4.5 core profile in the image). On
  MM's Mac, RViz and Gazebo's `shapes.sdf` world both render; Gazebo ran
  at about 76% of real time with the Docker VM at 4 CPUs and 6 GiB. That
  is one observation, not a benchmark; simulation work may need a bigger VM.
- The VNC server has no password and takes connections only from inside the
  container. noVNC is published on the host's 127.0.0.1 only; with
  `ROVER_NET=host` it listens on 127.0.0.1 itself. Nothing is reachable from
  the network.
- `docker/test_desktop.sh` checks that the page answers on 127.0.0.1 only
  and that the desktop has OpenGL 3.3 or newer.

## 2026-11-29: The pre-kickoff draft is reference only

**Accepted** by MM. Before the team kickoff, MM ran a session that drafted all
workstreams in one folder outside this repo (`ros2-rover-draft`, next to the
repo folder in `Robotics Projects/ROS 2 Rover/` on MM's machine). It is not
committed here. Owners build their own workstreams;
the draft may be read for ideas. Any file copied from it is committed with MM
as the author and listed under MM in `CONTRIBUTIONS.md`.

## 2026-11-29: The repo is public, at github.com/MayureshMore/ros2-rover

**Accepted** by MM. The repo sits on MM's personal account, like the other
team repos so far. It is public because branch protection on a free personal
account works only on public repos (a private team repo returned "Upgrade to
GitHub Pro or make this repository public"). ZP and SP are collaborators with
write access. Labels, milestones and branch protection are not set up yet;
MM decides when. Until then nobody pushes to `main` by hand. The
`<github-org>` placeholder in `CLAUDE.md` is left for the team to fill in all
four repos at once.

## 2026-11-29: The root commit becomes `main`

**Accepted** by MM; done 2026-11-29. The repo starts with one empty root commit. Setup work is
on `sp/chore/team-setup`, not `main`. When the GitHub repo is created, the
root commit is pushed as `main` so the setup PR has a base, and nothing else
is pushed to `main` directly.

## 2026-11-29: Commit trailer for AI assistance (open)

**Open.** Team `CLAUDE.md` section 4 says to keep the `Co-Authored-By` trailer
Claude Code adds. MM's own Claude Code settings say never to add AI
attribution to commits or PRs, so the setup commits have no such trailer. The
team needs to pick one rule and update `CLAUDE.md` in all four repos.

## Pitfalls seen in the pre-kickoff draft (2026-11-29)

Not decisions; things the draft hit on Jazzy, recorded so nobody loses time on
them again. Each was observed in a `ros:jazzy` container.

- **twist_mux 4.5 publishes `TwistStamped` by default.** A base expecting
  `geometry_msgs/Twist` never moved until `use_stamped: false` was set in the
  twist_mux parameters.
- **xacro `$(dirname)` inside `xacro.load_yaml(...)`** failed with "Cannot
  substitute $(dirname)". A path relative to the xacro file
  (`'../config/rover_geometry.yaml'`) with `lazy_eval="false"` on the property
  worked.
- **slam_toolbox is a lifecycle node.** Started as a plain `Node` it stays
  unconfigured; including its own `online_async_launch.py` brings it up.
- **The micro-ROS agent is not in the Jazzy apt repos.** The draft built it
  with `micro_ros_setup` (`create_agent_ws.sh`, `build_agent.sh`).
- **micro_ros_platformio needs PlatformIO's own virtualenv** at
  `~/.platformio/penv` (create it with `python3 -m venv` if PlatformIO came
  from pip) and, on macOS, GNU binutils. Building inside an `ubuntu:24.04`
  container avoided the binutils problem.
- **Gazebo in CI needs headless rendering** for the GPU lidar: run the server
  with `gz sim -s --headless-rendering`.
- **Unresolved:** a Nav2 goal in simulation ended `ABORTED`; bt_navigator
  timed out waiting for `compute_path_to_pose`. That run shared the CPU with a
  firmware build, so the cause is not known yet.
