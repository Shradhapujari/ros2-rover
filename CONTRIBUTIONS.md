# Contributions

Who did what in `ros2-rover` (P3). Update your own section in every PR. Resume
bullets and any paper credit come from this file only.

Lead: SP. Team of 3; each person owns one workstream.

## Mayuresh More (MM): networking, CI and Docker

- 2026-11-29: Repository setup on the lead's branch `sp/chore/team-setup`:
  team rules (`CLAUDE.md`), `CODEOWNERS`, PR template, this file,
  `docs/STATUS.md`, `docs/handoff.md`, `docs/decisions.md`, `.gitignore`,
  `.env.example`, pre-commit hooks and the CI workflow. Setup is the lead's
  task; MM drove this session because SP was not at the keyboard, and SP
  reviews it.
- 2026-11-30: Dev and CI Docker image (plan task MM-2): `Dockerfile` with
  `robot` and `dev` targets, `docker/` scripts, and CI that builds both
  images on amd64 and arm64 and tests the workspace inside `dev`.
- 2026-11-30: micro-ROS agent for bench tests (plan task MM-4, laptop part):
  `docker/agent.sh` runs the official agent image over serial or UDP;
  `docker/test_agent.sh` and `docker/agent-test/` test it end to end with
  micro-ROS's demo client.
- 2026-11-30: Branch protection on `main` (plan task MM-1, part) and a CI
  job that keeps the required build check's name stable.
- 2026-11-30: Labels and weekly milestones W1-W9 on GitHub (plan task
  MM-1, rest).
- 2026-11-30: Raspberry Pi setup script (plan task MM-3):
  `scripts/pi/setup.sh` and `scripts/pi/usb_ids.sh`.
- 2026-11-30: micro-ROS agent as a boot service on the Pi (plan task MM-4,
  Pi part): the `rover-microros-agent` systemd unit from `setup.sh`.
- 2026-11-30: Wi-Fi round-trip test tool (plan task MM-6, tool only):
  `rover_network` with `rtt_probe` and `rtt_echo`, tests, and
  `ROVER_NET=host` for `docker/run.sh`.
- 2026-11-30: Robot image without test or screen dependencies (follow-up
  to MM-2): rosdep dependency types, `ROBOT_SKIP_KEYS`, and
  `-DBUILD_TESTING=OFF` in the `Dockerfile`.
- 2026-11-30: Browser desktop for RViz and Gazebo in the dev image
  (follow-up to MM-2): `rover-desktop`, `ROVER_GUI=1` for `docker/run.sh`,
  and `docker/test_desktop.sh`.

## Zeel Patel (ZP): URDF, simulation, slam_toolbox and Nav2

- Nothing merged yet.

## Shradha Pujari (SP): lead; hardware, ESP32 firmware and PID, odometry

- Nothing merged yet.
