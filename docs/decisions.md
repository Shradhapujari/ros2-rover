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

## 2026-11-30: Branch protection on `main`

**Accepted** by MM (repo owner; part of plan task MM-1), following
`CLAUDE.md` section 3. Branch protection on `main`:
- Changes come only through pull requests with 1 approving review. Code
  owner review is not required, because the reviewer must not own the
  workstream.
- Required checks: `Lint and secret scan` and `colcon build and test
  (Jazzy)`. A branch does not have to be up to date with `main` to merge.
- Linear history is required, which fits "Rebase and merge". No
  force-pushes, no deleting `main`.
- The rules apply to admins too, so the repo owner cannot push to `main` or
  merge without a review either.
- Repo merge settings: "Rebase and merge" is the only merge method, so each
  commit keeps its real author, and merged branches are deleted
  automatically. When a stacked PR's base branch is deleted this way, GitHub
  moves that PR's base to the merged PR's base.

`colcon build and test (Jazzy)` is the build job's name on the setup branch.
From MM-2 on, a small job with that name passes only when every job of the
build matrix passed, so the required check keeps its name whatever the
matrix holds.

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
