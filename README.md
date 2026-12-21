# ros2-rover

A differential-drive rover on ROS 2 Jazzy that maps a room and drives itself
to goals. An ESP32 runs the wheel-speed PID over micro-ROS; a Raspberry Pi 5
runs wheel odometry, slam_toolbox and Nav2; the same stack runs in Gazebo
Harmonic. Team of 3; see [`CONTRIBUTIONS.md`](CONTRIBUTIONS.md) for who owns
what.

> **TL;DR**
> - **Status:** setup. Packages are on feature branches; `src/` is not on `main` yet.
> - **How it fits together:** [`ARCHITECTURE.md`](ARCHITECTURE.md)
> - **What's happening this week:** [`docs/STATUS.md`](docs/STATUS.md)
> - **Why things are the way they are:** [`docs/decisions.md`](docs/decisions.md)
> - **Rules for every session and PR:** [`CLAUDE.md`](CLAUDE.md)

## Contents

1. [Tech stack](#tech-stack)
2. [Workstreams](#workstreams)
3. [Folder structure](#folder-structure)
4. [Local setup](#local-setup)
5. [PR and commit workflow](#pr-and-commit-workflow)
6. [Keeping the docs current](#keeping-the-docs-current)
7. [Claude Code skills](#claude-code-skills)
8. [Results](#results)
9. [What failed and how I fixed it](#what-failed-and-how-i-fixed-it)

## Tech stack

| Layer | What we use |
|---|---|
| Middleware | ROS 2 Jazzy on Ubuntu 24.04 |
| Simulation | Gazebo Harmonic (`ros_gz`) |
| Mapping and navigation | slam_toolbox, Nav2, twist_mux |
| Microcontroller | ESP32, PlatformIO, micro-ROS (USB serial to the Pi) |
| Robot computer | Raspberry Pi 5, RPLIDAR |
| DDS | Fast DDS, unless the Wi-Fi tests favour Cyclone DDS (decision 6) |
| Build | colcon (ROS), PlatformIO (firmware), one `ros:jazzy`-based Docker image for laptop, CI and Pi |
| Quality | pre-commit: ruff (Python), clang-format (C/C++), gitleaks, hygiene hooks |
| CI | GitHub Actions |

## Workstreams

| Workstream | Owner |
|---|---|
| Networking: ROS 2/DDS over Wi-Fi, micro-ROS agent link, link-drop handling, remote access and monitoring, CI and Docker | Mayuresh More (MM) |
| URDF, Gazebo simulation, slam_toolbox and Nav2 configuration and tuning | Zeel Patel (ZP) |
| Hardware build, wiring, ESP32 firmware and PID, odometry drift tests (lead) | Shradha Pujari (SP) |

Each owner writes their own section below as the work lands.

## Folder structure

The repo root is the colcon workspace. Paths marked *(planned)* are on
feature branches and land on `main` as their PRs merge.

```
ros2-rover/
├── src/                      ROS 2 packages (planned)
│   ├── rover_description/    URDF, RViz, rover_geometry.yaml        ZP (+SP)
│   ├── rover_gazebo/         worlds, ros_gz_bridge, sim launch      ZP
│   ├── rover_base/           base controller: kinematics, odometry  SP + ZP
│   ├── rover_navigation/     slam_toolbox + Nav2 params, maps       ZP + SP
│   ├── rover_calibration/    PID step tool, drift tests, plots      SP
│   ├── rover_network/        agent launch, DDS, link monitor        MM
│   └── rover_bringup/        robot.launch.py, sim.launch.py         MM
├── firmware/                 ESP32 PlatformIO project (planned)     SP
├── hardware/                 bill of materials, photos              SP
├── docker/, Dockerfile       images (planned)                       MM
├── scripts/                  result-producing scripts (planned)
├── results/                  measured results, written by scripts (planned)
├── docs/
│   ├── STATUS.md             weekly status (lead)
│   ├── handoff.md            end-of-session log
│   ├── decisions.md          dated design and test decisions
│   └── interfaces.md         topics, frames, QoS, geometry (planned)
├── .github/                  CI, CODEOWNERS, PR template
├── ARCHITECTURE.md           how the system fits together
├── CLAUDE.md                 team rules
└── CONTRIBUTIONS.md          who did what
```

`firmware/` sits outside `src/` so colcon never crawls the micro-ROS sources
PlatformIO downloads.

## Local setup

**You need:** git, Python 3.12, Docker. PlatformIO only if you touch the
firmware.

**1. Clone**

```bash
git clone https://github.com/MayureshMore/ros2-rover.git
```

```bash
cd ros2-rover
```

**2. Install the commit hooks** (once per machine, then once per clone)

```bash
pip install pre-commit
```

```bash
pre-commit install
```

```bash
pre-commit run --all-files
```

**3. Copy the env template** and fill in your values. `.env` is git-ignored;
never commit it.

```bash
cp .env.example .env
```

**4. Build and test the ROS packages** inside a `ros:jazzy` container, from
the repo root. This step works once `src/` is on `main`; until then, run it
on a branch that has `src/`.

```bash
docker run -it --rm -v "$PWD":/ws -w /ws ros:jazzy bash
```

Then, inside the container:

```bash
source /opt/ros/jazzy/setup.bash
apt-get update
rosdep update --rosdistro jazzy && rosdep install --from-paths src --ignore-src -y
colcon build --base-paths src
colcon test --base-paths src && colcon test-result --verbose
```

**5. Firmware** (SP's workstream, from `firmware/`):

```bash
pio test -e native
```

```bash
pio run -e esp32
```

Hardware rule: no motor commands unless SP has confirmed the rover is clear
and powered correctly.

## PR and commit workflow

```mermaid
flowchart LR
    A[Issue] --> B["Branch<br/>initials/type/desc"]
    B --> C["Commit<br/>pre-commit runs"]
    C --> D[Push + open PR]
    D --> E{CI}
    E -- red --> C
    E -- green --> F["Review by a<br/>non-owner"]
    F --> G["Rebase and merge<br/>(lead)"]
    G --> H[Delete branch]
```

| Step | Rule |
|---|---|
| Branch | `<initials>/<type>/<short-desc>`, e.g. `sp/fix/odom-drift`. Never commit to `main`. |
| Commit | Conventional Commits: `type(scope): summary`, then `Refs: #issue`. Author = the person who did the work. |
| Every commit | pre-commit runs ruff, clang-format, gitleaks and hygiene hooks. A failing hook blocks the commit. |
| PR | One issue, under ~400 changed lines. Fill in [the PR template](.github/pull_request_template.md). |
| CI on every PR | `CI`: pre-commit on all files, gitleaks on full history, colcon build and test in `ros:jazzy`. `Docs check`: see below. |
| Review | One approval from someone who does not own that workstream ([`CODEOWNERS`](.github/CODEOWNERS)). |
| Merge | CI green, approved, "Rebase and merge", delete the branch. |
| Session end | Update [`docs/handoff.md`](docs/handoff.md), commit, push. |

Full rules: [`CLAUDE.md`](CLAUDE.md) sections 2 to 4.

## Keeping the docs current

The `Docs check` workflow runs on every PR (and again when the PR
description is edited):

- PR touches `src/`, `firmware/`, `docker/`, `Dockerfile`, `scripts/` or
  `.github/workflows/`, **and** changes neither `README.md` nor
  `ARCHITECTURE.md` → **check fails**.
- To pass, either update the docs in the same PR, or tick
  **"Docs checked"** in the PR template if nothing in them changed.

So every feature PR either updates these two files or states that it
didn't need to.

## Claude Code skills

| Skill | Where | What it does here |
|---|---|---|
| `rover-tracker` | `.claude/skills/rover-tracker/` (this repo) | Planning-with-files board in `docs/NOW.md`: one Doing item per person, max 3 Next, every line ends in a next step under 30 minutes. Runs at session start and end. |
| `ponytail` | SP's plugin | Smallest change that works: reuse what exists, no speculative code. |
| `caveman` | SP's plugin | Short replies in chat. Code, commits and PRs stay in normal prose. |
| `superpowers` | SP's plugin | Process skills: planning, test-driven development, debugging, verification before "done". |

Only `rover-tracker` lives in the repo; the others are personal and
optional. Team rules in [`CLAUDE.md`](CLAUDE.md) apply to every session
whatever skills are on.

## Results

Generated from `results/` by scripts; nothing here is typed in by hand.
TODO(measure).

## What failed and how I fixed it

Each owner adds entries for their workstream.
