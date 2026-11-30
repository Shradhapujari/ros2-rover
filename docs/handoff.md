# Handoff

Updated at the end of every session. Newest first. Each entry: who drove,
branch, done, next, blockers.

## 2026-11-30: MM drove (MM-2 follow-up: robot image dependencies)

Branch: `mm/fix/robot-image-deps`, stacked on `mm/feat/dev-desktop`.

**Done**
- Reviewing Zeel's PR #6 showed that `rover_description`'s RViz,
  joint_state_publisher and `liburdfdom-tools` dependencies would be
  installed in the robot image. The robot image now installs build and run
  dependencies only, skips `ROBOT_SKIP_KEYS`, and builds without tests.
- Checked with Zeel's `src/rover_description` added in a scratch copy of the
  repo (not committed here). In the robot image: rosdep now adds nothing,
  where it added those three packages before; the workspace builds; xacro
  turns the URDF into 6 links. In the dev image: all three are installed,
  and `docker/build_and_test.sh` passes (16 tests).

**Next**
- The review draft for PR #6 is ready for MM to post from MM's account.
  Its S6 note ("I'll skip those keys in the robot image") is this change.

**Blockers**
- None new.

## 2026-11-30: MM drove (MM-2 follow-up: desktop for RViz and Gazebo)

Branch: `mm/feat/dev-desktop`, stacked on `mm/feat/network-rtt-test`.

**Done**
- `rover-desktop` in the dev image (TigerVNC, openbox, noVNC) and
  `ROVER_GUI=1` for `docker/run.sh`. On MM's Mac: RViz and Gazebo's
  `shapes.sdf` render in the browser; a terminal opens from the desktop
  menu with ROS set up; with `ROVER_NET=host` the page still loads and
  listens on 127.0.0.1 only. `docker/test_desktop.sh` passes.
- The local `ros2-rover:dev` image is rebuilt with it, so `rover-desktop`
  also works from branches without these scripts:
  `docker run --rm -it -p 127.0.0.1:6080:6080 -v "$PWD:/ws" -w /ws ros2-rover:dev rover-desktop`.
- Zeel accepted the GitHub invite, so the setup PR's review is no longer
  blocked on it.

**Next**
- Zeel's ZP-1 RViz check can use it now.
- Gazebo's `shapes.sdf` ran at about 76% of real time with the Docker VM at
  4 CPUs and 6 GiB. Consider a bigger VM before ZP-2 and ZP-5.

**Blockers**
- None new.

## 2026-11-30: MM drove (MM-1, MM-3, MM-4 Pi part, MM-6)

Branches, stacked in this order on `mm/feat/microros-agent`:
`mm/feat/pi-setup`, `mm/feat/pi-agent-service`, `mm/feat/network-rtt-test`.

**Done**
- MM-1 complete: labels (`owner:*`, `ws:*`, `type:*`, `blocked`) and
  milestones W1 to W9 (each due on its Friday) on GitHub, besides the branch
  protection and merge settings.
- MM-3: `scripts/pi/setup.sh` and `scripts/pi/usb_ids.sh`. In an Ubuntu
  24.04 arm64 VM (Lima): a fresh run passed in 127 s including the robot
  image build, and `ros2 doctor` passed all checks. A second run took 7 s;
  a reboot kept the hostname; a bad hostname or USB ID stops the script
  before it changes anything.
- MM-4, Pi part: `rover-microros-agent.service` from `setup.sh`. In the VM,
  UDP mode runs, listens on 8888 and starts again after a reboot; serial
  mode starts and stops with simulated plug and unplug events (udev add and
  remove on a VM serial port named `/dev/esp32` by a test rule).
- MM-6, tool only: `rover_network` with `rtt_probe` and `rtt_echo`; 7 tests
  pass in the dev image; a smoke run between two containers with
  `ROVER_NET=host docker/run.sh` wrote a CSV and JSON as planned.

**Next**
- Once the Pi arrives (SP-1): run `scripts/pi/setup.sh` on a fresh SD card
  (MM-3's done-when), set the ESP32 and lidar USB IDs, and check the agent
  service with the real ESP32 (MM-4's done-when).
- MM-6 runs wait for L-2 and the Pi. MM's laptop is a Mac: Docker's VM is
  not on the Wi-Fi network by default, so try colima's bridged network mode
  or use a Linux laptop for the probe side.
- MM-5 waits for SP-2; MM-7 for ZP-3 and ZP-4; MM-8 for MM-7, SP-4 and L-2;
  MM-9 for MM-6 and MM-7.
- After the setup PR merges, rebase the whole stack onto `main` (one
  `git rebase --update-refs`), force-pushing only MM's own branches. PR #2
  and the branches above it do not have PR #1's last three commits yet (the
  required-check job and its docs); the rebase brings them in.
- `CODEOWNERS`: add `/scripts/pi/` for MM once the plan's `CODEOWNERS`
  update has merged.
- `rover_network`'s license is `TODO`: the repo has no license yet; the
  team should pick one.

**Blockers**
- The Raspberry Pi 5 (SP-1).
- Zeel's GitHub invite, which the setup PR's review waits on.

## 2026-11-30: MM drove (MM-4)

Branch: `mm/feat/microros-agent` (stacked on `mm/feat/docker-image`). Plan
task MM-4, laptop part.

**Done**
- Draft PR #1 (MM-2, Docker image) is open; its CI passed on amd64 and arm64.
- Protected `main` (part of MM-1): pull requests only, 1 approval, required
  checks `Lint and secret scan` and `colcon build and test (Jazzy)`, linear
  history, admins included. PR #1 got a job with that build check name that
  passes only when both architectures pass (decision entry "Branch
  protection on `main`").
- Repo merge settings: "Rebase and merge" only; merged branches are deleted
  automatically.
- `docker/agent.sh`: runs the official micro-ROS agent image, pinned by
  digest, over serial (`--device`) or UDP, on the host network.
- `docker/test_agent.sh` with `docker/agent-test/` (micro-ROS's `ping_pong`
  demo built for Linux): passes locally on arm64 (colima) in about 20 s.
  The client exits with an error when no agent runs, so it cannot bypass the
  agent.
- Serial path: the agent opened a passed-through VM serial port and then
  failed only because that port has no hardware behind it. Not tested with
  an ESP32.
- `docker stop` stops the agent in under a second (`--init`).
- Decision entry "micro-ROS agent"; README section; `CONTRIBUTIONS.md`.

**Next**
- SP: settle the serial baud rate and the UDP port in L-1; the agent's
  defaults are 115200 and 8888.
- MM: agent as a boot service on the Pi (MM-4 part 2, after MM-3). Check
  then what the agent does when the ESP32 is unplugged and plugged back in
  (`--device` is fixed at container start); this matters for MM-8.
- MM-6: ROS 2 containers that use `--net=host` also need `--ipc=host` (see
  the decision entry).

**Blockers**
- Which laptop runs SP's bench tests? On macOS the agent container cannot
  reach a real ESP32 (no USB passthrough, VM network). Then the bench agent
  runs on the Pi or a Linux laptop.

## 2026-11-30: MM drove

Branch: `mm/feat/docker-image` (stacked on `sp/chore/team-setup`; rebase onto
`main` after the setup PR merges). Plan task MM-2.

**Done**
- `Dockerfile` with `robot` (Pi, no Gazebo, workspace built) and `dev`
  (adds Gazebo Harmonic, `nav2_bringup`, RViz) targets; `docker/run.sh`,
  `docker/build_and_test.sh`, `docker/entrypoint.sh`; `.dockerignore`.
- CI `build-test` now builds both images natively on amd64 and arm64 runners
  and runs `docker/build_and_test.sh` inside `dev`.
- Checked locally on arm64 (colima): hadolint, shellcheck and actionlint
  pass; both images build; `docker/run.sh docker/build_and_test.sh` passes on
  the current workspace. With a two-package fixture, the robot image builds
  the normal package, skips `rover_gazebo`, has no Gazebo, and rosdep
  installs a declared dependency; the dev image has `ros_gz_sim`; build and
  test passes with 2 tests and fails when a test fails.

**Next**
- MM: open the PR (ZP reviews). Its CI run is the first amd64 build; amd64
  was not built locally (not enough disk in the colima VM for an emulated
  build).
- MM: MM-4 (micro-ROS agent container for SP's bench tests) in W2; MM-3 once
  the Pi is on hand.

**Blockers**
- Setup PR not opened yet (SP); ZP has not accepted the collaborator invite.

## 2026-11-29: MM drove

Branch: `sp/chore/team-setup` (plan draft on `sp/docs/plan`)

**Done**
- Created the local repo with an empty root commit and the setup branch.
- Added the team rules, `CODEOWNERS`, PR template, `CONTRIBUTIONS.md`, these
  docs, `.gitignore`, `.env.example`, pre-commit hooks and the CI workflow.
- Checked in `python:3.12-slim` and `ros:jazzy` containers: all hooks pass,
  gitleaks and detect-private-key reject a planted fake key, and the colcon
  job passes with no packages, passes with a dummy package, and fails when a
  test fails.
- Created the public repo `MayureshMore/ros2-rover`, pushed the root commit
  as `main` and pushed this branch; invited ZP and SP as collaborators with
  write access.
- Drafted `docs/plan.md` on `sp/docs/plan`, which is stacked on this branch.

**Next**
- SP: accept the invite, then open the setup PR from your own account with
  the title and body in `/tmp/pr-sp-chore-team-setup.md` (a copy sits next
  to the repo folder in `Robotics Projects/ROS 2 Rover/`). ZP reviews it (MM
  wrote the commits); SP merges with "Rebase and merge".
- ZP: accept the invite and review the setup PR.
- MM: labels, milestones and branch protection, when MM decides.
- All: review `docs/plan.md` on `sp/docs/plan`; after SP approves, create the
  issues.

**Blockers**
- ZP's commit email is not confirmed yet.
- Team `CLAUDE.md` section 4 (keep the AI co-author trailer) conflicts with
  MM's own rules; no trailer was added. The team needs to pick one.
