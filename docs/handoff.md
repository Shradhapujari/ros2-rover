# Handoff

Updated at the end of every session. Newest first. Each entry: who drove,
branch, done, next, blockers.

## 2026-11-30: ZP drove (ZP-2 Gazebo world, first version)

Branch: `zp/feat/gazebo`, stacked on `zp/feat/urdf`. Plan task ZP-2.

**Done**
- `rover_description/urdf/rover.gazebo.xacro`: DiffDrive (moves the model
  from `/cmd_vel`; its odometry and TF go to `/model/rover/gz_*` topics that
  are never bridged), JointStatePublisher for the two wheel joints, a
  `gpu_lidar` on `lidar_link` (placeholder 360 samples, 10 Hz, 0.15-12 m
  until SP-1 names the model), frictionless caster.
- `src/rover_gazebo`: `worlds/rover_room.sdf` (6 x 4 m room, 4 obstacles,
  Sensors system on ogre2, 2 ms physics step), `config/gz_bridge.yaml`
  (`/clock`, `/cmd_vel`, `/wheel_states`, `/scan` only) and
  `launch/gazebo.launch.py` (`headless`, `world`, `use_sim_time`, spawn pose).
- `test/test_sim_config.py`: world systems, static obstacles, exactly the
  planned bridge topics, DiffDrive odometry not bridged, DiffDrive geometry
  equals the YAML, wheel states and scan topics match the bridge.

**Next**
- Run it in the dev image (`rover-desktop`): teleop moves the rover, record a
  GIF under 1 MB or `/wheel_states` following the keys. Not run yet: no
  Docker on ZP's laptop.
- Then drive it with the base controller (#8) and compare `/odom` with
  Gazebo's pose (TODO(measure)).

**Blockers**
- Same as before: no Docker here; ask MM for a sim run or set up Docker.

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
