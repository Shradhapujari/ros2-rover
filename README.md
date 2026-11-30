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
