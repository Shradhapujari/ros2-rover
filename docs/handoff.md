# Handoff

Updated at the end of every session. Newest first. Each entry: who drove,
branch, done, next, blockers.

## 2026-11-30: ZP drove (ZP-3 base controller, first version)

Branch: `zp/feat/base-controller`, stacked on `zp/feat/urdf` (it reads
`rover_geometry.yaml`). Plan task ZP-3.

**Done**
- `src/rover_base` (ament_python): `kinematics.py` (wheel speeds, body twist,
  odometry from wheel position changes with a mid-step heading, calibration
  factors) and the `base_controller` node: `/cmd_vel` to `/wheel_cmd` at
  50 Hz with zeros once `/cmd_vel` is over 0.5 s old (node clock, so it works
  with `use_sim_time`); `/wheel_states` to `/odom`, TF `odom`->`base_link`
  and `/joint_states`, joints looked up by name, first message only sets the
  reference. `launch/base_controller.launch.py` (`use_sim_time`,
  `geometry_file`).
- 12 kinematics unit tests pass locally (no ROS). The two node tests (stale
  `/cmd_vel` drops to zeros; odometry from swapped-order wheel states) need
  rclpy, so they run in CI only.

**Next**
- Agree the calibration formula with SP in L-1. The code uses a proposed
  UMBmark-style definition (see `calibrated_geometry`); changing it is one
  function.
- QoS from L-1. Drive it in sim once ZP-2 exists and compare `/odom` with
  Gazebo's true pose (TODO(measure)).
- Tell MM the launch file name and arguments for MM-7.

**Blockers**
- L-1 (`docs/interfaces.md`) not started. `CODEOWNERS` lists
  `/src/rover_base/` under SP, but plan decision 2 gives it to ZP; SP to fix
  in `CODEOWNERS`.

## 2026-11-30: ZP drove (ZP-1 URDF)

Branch: `zp/feat/urdf`, off `sp/chore/team-setup`. Plan task ZP-1.

**Done**
- `src/rover_description` (ament_cmake): `config/rover_geometry.yaml` with
  the plan 7.3 keys plus chassis, caster and mass keys, all
  `placeholder: true`; `urdf/rover.urdf.xacro` reading it;
  `launch/display.launch.py` (`use_sim_time`, `rviz`, `jsp` args);
  `rviz/display.rviz` with `base_link` as fixed frame.
- `test/test_urdf.py`: plan keys present, `check_urdf` accepts the model,
  tree rooted at `base_link` with all six frames, wheel joints, radii and
  lidar mount match the YAML, every non-root link has mass and inertia.
- Locally on Windows (xacro from source, no ROS): 7 of 8 tests pass and
  ruff is clean. The `check_urdf` test needs `liburdfdom-tools`, so it only
  runs in CI or the dev image.

**Next**
- Open the PR (base `sp/chore/team-setup`) so CI runs the full test with
  `check_urdf`; reviewer SP.
- RViz check through `rover-desktop` (noVNC) once the dev image is at hand;
  add a screenshot to the PR.
- Real values once SP-1 names the wheels and lidar.

**Blockers**
- No Docker on ZP's Windows laptop yet, so no colcon build here.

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
