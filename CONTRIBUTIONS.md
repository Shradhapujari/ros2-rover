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
- 2026-11-30: MM-5 firmware CI (`mm/feat/firmware-ci`, stacked on
  `sp/feat/firmware-skeleton`): the `Firmware build and native tests` job in
  `.github/workflows/ci.yml` runs `pio test -e native` and `pio run -e esp32`
  on every PR with PlatformIO Core pinned. Checked on GitHub: it passes on
  SP's firmware and fails on a deliberately broken test (reverted).

## Zeel Patel (ZP): URDF, simulation, slam_toolbox and Nav2

- Nothing merged yet.

## Shradha Pujari (SP): lead; hardware, ESP32 firmware and PID, odometry

- 2026-11-30: SP-2 firmware skeleton, session 1 (`sp/feat/firmware-skeleton`):
  PlatformIO project in `firmware/` with ESP32 and native environments; wheel-speed
  PID with feed-forward and anti-windup, encoder tick conversion, 0.5 s command
  watchdog and acceleration ramp as plain C++ in `firmware/lib/control/`; 17 native
  Unity tests. Written with Claude Code; not taken from the pre-kickoff draft.
- 2026-11-30: SP-2 session 2: quadrature decoder and per-wheel controller step in
  `firmware/lib/control/`, TB6612FNG motor driver, encoder interrupts and the 50 Hz
  loop in `firmware/src/main.cpp`; 23 native tests. Not yet run on a board.
