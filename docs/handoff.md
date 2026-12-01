# Handoff

Updated at the end of every session. Newest first. Each entry: who drove,
branch, done, next, blockers.

## 2026-11-30: MM drove (MM-5)

Branch: `mm/feat/firmware-ci`, stacked on SP's `sp/feat/firmware-skeleton`
(3d79863) so the job runs on the real firmware. Draft PR #12.

**Done**
- `firmware` job in `.github/workflows/ci.yml`, named `Firmware build and
  native tests`: `ubuntu-24.04` (amd64), PlatformIO Core 6.2.0 from pip, then
  `pio test -e native` and `pio run -e esp32` from `firmware/`. No path
  filter and no `~/.platformio` cache; `docs/decisions.md` says why.
- The job sits between `lint` and `build-test`, so `ci.yml` merges cleanly
  with the rewrite in #1 (checked with `git merge-tree`).
- Checked locally: actionlint 1.7.7 and pre-commit pass; `pio test -e native`
  passes in `python:3.12-slim` with PlatformIO 6.2.0. The ESP32 env was not
  built locally because colima's disk is nearly full.
- Checked on GitHub: run 46562467123 passed on SP's firmware (native tests
  and ESP32 build). Run 46562868996 failed on commit dacb0ef, which breaks
  one encoder test; ebfe833 reverts it.

**Next**
- After SP's firmware PR and #1 merge: rebase this branch onto `main`
  (`ci.yml` merges cleanly; `docs/handoff.md` and `CONTRIBUTIONS.md` need a
  hand merge), then mark #12 ready for review.
- MM: add `Firmware build and native tests` to the required checks on `main`
  once the job is on `main`. Before that, PRs into `main` never get the
  check and would be blocked.
- SP: `espressif32@9.0.0` installs the RISC-V toolchain and gdb for an
  `esp32dev` build. That download is about half of the ESP32 step in CI;
  SP's call whether to trim it.

**Blockers**
- Setup PR and SP's firmware PR not opened yet, so nothing can merge.

## 2026-11-30: SP drove (SP-2 firmware skeleton, session 2)

Branch: `sp/feat/firmware-skeleton`. Session ran on SP's Mac.

**Done**
- `lib/control/quadrature.h` (table decoder, 4 counts per cycle, missed edge
  counts 0) and `lib/control/wheel_controller.h` (one wheel's 50 Hz step:
  ticks to speed, ramp, PID; stopped = duty 0 and a clean restart).
- `src/main.cpp`: TB6612FNG driver (IN1/IN2/PWM per channel, duty 0 = short
  brake), encoder interrupts on both edges of A and B, 50 Hz loop. Hardware is
  never touched while `config.h` has a pin at -1 or ticks per rev at 0.
- `platformio.ini` pins `espressif32@9.0.0`.
- Checked: `pio test -e native` 23 passed; `pio run -e esp32` builds with no
  warnings, also once with dummy pins so the hardware path compiles and links
  (config reverted); pre-commit passes. Not run on a board yet.

**Next**
- SP-1: confirm the motor driver (TB6612FNG assumed) and the board.
- SP-3: fill the pins in `config.h`; check the motor and encoder signs on the
  bench (right side assumed -1).
- SP-4: wheel commands and `watchdog.feed()` come from `/wheel_cmd`. Check that
  `micro_ros_platformio` supports this platform (Arduino-ESP32 core 4.x); pin
  an older platform if not.
- After the setup PR merges: rebase onto `main`, open the PR (MM reviews).

**Blockers**
- Setup PR not opened yet, so nothing can merge.

## 2026-11-30: SP drove (SP-2 firmware skeleton, session 1)

Branch: `sp/feat/firmware-skeleton`, based on `sp/chore/team-setup` because
`main` is still empty. Session ran on SP's Mac, not MM's machine.

**Done**
- PlatformIO project in `firmware/` with `esp32` and `native` environments.
- `firmware/lib/control/`: wheel-speed PID (feed-forward, derivative on
  measurement, anti-windup), encoder tick conversion with per-wheel sign,
  0.5 s command watchdog, acceleration ramp. Plain C++, no Arduino headers.
- `firmware/include/config.h`: pins, ticks per wheel rev and PID gains left
  as TODO (-1 or 0) until SP-1, SP-3, SP-5 and SP-6. `src/main.cpp` is a
  stub that drives no motors.
- Checked: `pio test -e native` 17 passed (the anti-windup test fails when
  the guard is removed); `pio run -e esp32` builds with no warnings;
  clang-format clean.

**Next**
- SP-2 session 2: motor driver PWM (LEDC), quadrature encoder interrupts,
  50 Hz control loop in `main.cpp`. Pins come from SP-1 and SP-3.
- After the setup PR merges: rebase this branch onto `main`, open the PR
  (MM reviews), then MM adds the firmware CI job (MM-5).
- Board in `platformio.ini` is `esp32dev`; change it if SP-1 finds another.

**Blockers**
- Setup PR not opened yet, so nothing can merge.
- Pre-commit hooks were not installed on SP's Mac; clang-format was run by
  hand. (Installed later the same day.)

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
