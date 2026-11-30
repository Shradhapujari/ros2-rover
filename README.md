# ros2-rover

A differential-drive rover on ROS 2 Jazzy: an ESP32 runs the motor PID over
micro-ROS, a Raspberry Pi 5 runs wheel odometry, slam_toolbox mapping and Nav2,
and the same stack runs in Gazebo Harmonic. Team of 3; see
[`CONTRIBUTIONS.md`](CONTRIBUTIONS.md) for who owns what.

Status: setup. Weekly status is in [`docs/STATUS.md`](docs/STATUS.md) and
design decisions in [`docs/decisions.md`](docs/decisions.md).

## Workstreams

| Workstream | Owner |
|---|---|
| Networking: ROS 2/DDS over Wi-Fi, micro-ROS agent link, link-drop handling, remote access and monitoring, CI and Docker | Mayuresh More (MM) |
| URDF, Gazebo simulation, slam_toolbox and Nav2 configuration and tuning | Zeel Patel (ZP) |
| Hardware build, wiring, ESP32 firmware and PID, odometry drift tests (lead) | Shradha Pujari (SP) |

Each owner writes their own section below as the work lands.

## Development

Everything builds inside Docker, so laptops, CI and the Pi share one ROS 2
Jazzy environment. On macOS, Docker Desktop or colima both work.

```bash
docker build --target dev -t ros2-rover:dev .   # Jazzy, Nav2, Gazebo Harmonic
docker/run.sh                                   # shell in /ws, repo mounted
docker/run.sh docker/build_and_test.sh          # colcon build and test, as CI
```

ROS packages live in `src/`. The image installs their dependencies with
rosdep when it is built, so rebuild it after changing any `package.xml`. The
`robot` target is the image for the Raspberry Pi: no Gazebo, and the
workspace already built.

```bash
docker build --target robot -t ros2-rover:robot .
```

RViz and the Gazebo window run in a desktop inside the container, which a
browser shows, so no X server is needed on the host (macOS included):

```bash
ROVER_GUI=1 docker/run.sh   # then open http://localhost:6080/vnc.html
docker/test_desktop.sh      # checks the desktop page and its OpenGL
```

Start RViz or Gazebo from that shell, or from a terminal on the desktop
(right-click it). OpenGL runs on the CPU, so heavy scenes are slow. The page
is reachable from this machine only.

The ESP32 talks to ROS 2 through the micro-ROS agent, which runs in its own
container (the official image, pinned in `docker/agent.sh`). On the Pi or a
Linux laptop:

```bash
docker/agent.sh serial /dev/ttyUSB0   # ESP32 on USB; add the baud rate if not 115200
docker/agent.sh udp                   # ESP32 on Wi-Fi, UDP port 8888
```

The baud rate and port must match the firmware. The ESP32's topics then show
up in `ros2 topic list` on that machine, for example inside `docker/run.sh`.
To test the agent without an ESP32 (macOS works too):

```bash
docker/test_agent.sh   # micro-ROS demo client through the agent, both directions
```

### Raspberry Pi

1. Flash Ubuntu Server 24.04 LTS (64-bit) for the Raspberry Pi with Raspberry
   Pi Imager. In its OS customisation settings, set the user, an SSH public
   key and the Wi-Fi network.
2. Boot the Pi, SSH in, clone this repo, and in the clone run:

```bash
cp .env.example .env       # set ROVER_HOSTNAME; USB IDs once the devices are plugged in
scripts/pi/usb_ids.sh      # prints the USB IDs of the ESP32 and the lidar
sudo scripts/pi/setup.sh   # safe to run again after changing .env
```

The script sets the hostname (the Pi is then reachable as
`<hostname>.local`), turns on SSH and NTP time sync, installs Docker, gives
the ESP32 and the lidar fixed device names (`/dev/esp32`, `/dev/rplidar`)
from their USB IDs, builds the `robot` image and checks it with
`ros2 doctor`.

It also installs the micro-ROS agent as the service `rover-microros-agent`.
Over serial (the default once `ROVER_ESP32_USB_ID` is set) it starts when the
ESP32 is plugged in and stops when it is unplugged; with `ROVER_AGENT=udp` it
starts at boot. `journalctl -u rover-microros-agent` shows its log.

### Wi-Fi round-trip test

`rover_network` measures message loss and round-trip time between two
machines over DDS (plan task MM-6; the protocol is in `docs/plan.md`
section 6). The echo runs on the Pi, the probe on the laptop, both with the
same `msg` (`twist` or `scan`).

On the Pi, where the `robot` image has the workspace built in:

```bash
docker run --rm --net=host --ipc=host ros2-rover:robot \
  ros2 run rover_network rtt_echo --ros-args -p msg:=twist
```

On the laptop, inside `ROVER_NET=host docker/run.sh`, after
`colcon build --base-paths src` and `source install/setup.bash`:

```bash
ros2 run rover_network rtt_probe --ros-args -p msg:=twist -p rate_hz:=50.0 \
  -p duration_s:=300.0 -p run:=1 -p driver:=MM
```

The probe writes `results/network/<run_id>.csv` and `.json`. It times each
message on its own clock, so the two clocks need not agree, and a message
that never comes back counts as lost. Commit before a real run: the `.json`
records the commit, marked `-dirty` if there were uncommitted changes. On
macOS, Docker's VM is not on the Wi-Fi network by default, so the probe
cannot reach the Pi from there; see `docs/handoff.md`.

Lint and secret checks run on every commit through pre-commit:

```bash
pip install pre-commit   # once per machine
pre-commit install       # once per clone
pre-commit run --all-files
```

## Results

Generated from `results/` by scripts; nothing here is typed in by hand.
TODO(measure).

## What failed and how I fixed it

Each owner adds entries for their workstream.
