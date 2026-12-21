# Architecture

How the rover's pieces fit together. The source of truth for topic types,
rates, frames and QoS is `docs/interfaces.md` (on `sp/docs/interfaces` until
its PR merges); this file is the map, that
file is the contract. If they disagree, `docs/interfaces.md` wins and this
file gets fixed.

> **TL;DR**
> - **ESP32** = wheel-speed PID only. Takes wheel speeds in rad/s, reports wheel angles.
> - **Pi** = everything the robot computes: kinematics, odometry, SLAM, Nav2.
> - **Laptop** = teleop, RViz, monitoring, over Wi-Fi.
> - **Gazebo** replaces the ESP32 and lidar in sim; everything above them is the same.
> - **Two independent stops**: the base controller sends zeros after 0.5 s without `/cmd_vel`, and the ESP32 brakes after 0.5 s without `/wheel_cmd`.

Status: design agreed in the plan and `docs/interfaces.md` (draft L-1). The
packages below are on feature branches; numbers not measured yet are
`TODO(measure)`.

## 1. System at a glance

```mermaid
flowchart TB
    subgraph LAPTOP["Laptop (Wi-Fi, DDS)"]
        TELEOP[teleop]
        RVIZ[RViz]
        DIAG[diagnostic_aggregator]
    end

    subgraph PI["Raspberry Pi 5"]
        MUX[twist_mux]
        BASE["rover_base<br/>base controller"]
        RSP[robot_state_publisher]
        SLAM[slam_toolbox]
        NAV[Nav2]
        LIDAR[RPLIDAR driver]
        AGENT[micro-ROS agent]
        LINK[link monitor]
    end

    subgraph ESP["ESP32 (firmware/)"]
        PID["wheel PID<br/>+ 0.5 s watchdog"]
    end

    HW["Motors + encoders"]
    LIDARHW[RPLIDAR]

    TELEOP -- "/cmd_vel/teleop" --> MUX
    NAV -- "/cmd_vel/nav" --> MUX
    LINK -- "/link_lock" --> MUX
    MUX -- "/cmd_vel" --> BASE
    BASE -- "/wheel_cmd" --> AGENT
    AGENT <-- "USB serial, 460800 baud" --> PID
    PID <--> HW
    AGENT -- "/wheel_states" --> BASE
    AGENT -- "/wheel_states" --> LINK
    BASE -- "/odom + TF odom→base_link" --> SLAM
    BASE -- "/odom" --> NAV
    BASE -- "/joint_states" --> RSP
    LIDARHW --> LIDAR
    LIDAR -- "/scan" --> SLAM
    LIDAR -- "/scan" --> NAV
    SLAM -- "/map + TF map→odom" --> NAV
    LINK -- "/diagnostics" --> DIAG
    SLAM -. "/map" .-> RVIZ
```

If the Pi turns out too slow for SLAM and Nav2, those two move to the laptop
over Wi-Fi; nothing else changes (plan decision 7).

## 2. Real rover vs simulation

Sim swaps only the bottom layer. The base controller computes `/odom` from
`/wheel_states` in both, so odometry bugs show up in sim too (plan decision 5).

```mermaid
flowchart LR
    subgraph REAL[Real rover]
        E[ESP32 via micro-ROS agent]
        R[RPLIDAR driver]
    end
    subgraph SIM[Gazebo Harmonic]
        G["DiffDrive + lidar sensor<br/>via ros_gz_bridge"]
    end
    SAME["Same nodes above:<br/>twist_mux, rover_base, slam_toolbox, Nav2"]
    E -- "/wheel_states" --> SAME
    R -- "/scan" --> SAME
    G -- "/wheel_states, /scan, /clock" --> SAME
    SAME -- "/cmd_vel" --> G
```

In sim, Gazebo DiffDrive's own odometry and TF are not bridged, and every node
runs with `use_sim_time: true`.

In sim the robot moves from `/cmd_vel` through DiffDrive, not from
`/wheel_cmd`. So the base controller's 0.5 s stop does not stop the robot in
Gazebo; only the real rover has both stops.

## 3. Core modules

| Package / folder | Owner | Job | Talks to |
|---|---|---|---|
| `firmware/` | SP | Wheel-speed PID, encoder reading, 0.5 s watchdog, reconnect to the agent | agent: `/wheel_cmd` in, `/wheel_states` + `/wheel_debug` out, `/motor_config` in |
| `src/rover_base/` | SP + ZP | Base controller: `/cmd_vel` → wheel speeds (`/wheel_cmd`); `/wheel_states` → `/odom`, TF, `/joint_states` | twist_mux, ESP32, SLAM, Nav2 |
| `src/rover_description/` | ZP (+SP for geometry) | URDF/xacro, `config/rover_geometry.yaml` (wheel radius, separation, calibration factors) | read by URDF and base controller |
| `src/rover_gazebo/` | ZP | Worlds, `ros_gz_bridge` config, sim launch | replaces ESP32 + lidar in sim |
| `src/rover_navigation/` | ZP + SP | slam_toolbox and Nav2 params, saved maps, goal trial script | `/scan`, `/odom`, `/cmd_vel/nav` |
| `src/rover_calibration/` | SP | PID step tool, drift test, calibration scripts and plots | `/wheel_debug`, `/motor_config`, `results/` |
| `src/rover_network/` | MM | micro-ROS agent launch, DDS profiles, link monitor, network test scripts | `/link_lock`, `/diagnostics` |
| `src/rover_bringup/` | MM | `robot.launch.py`, `sim.launch.py`, twist_mux config | starts everything above |
| `docker/`, `scripts/pi/`, `.github/workflows/` | MM | Images, Pi setup, CI | build and test for all |

## 4. Data flow: a drive command, end to end

```mermaid
sequenceDiagram
    participant Op as Teleop / Nav2
    participant Mux as twist_mux
    participant Base as rover_base
    participant Esp as ESP32
    participant Slam as slam_toolbox

    Op->>Mux: /cmd_vel/teleop or /cmd_vel/nav
    Mux->>Base: /cmd_vel (highest priority, unless locked)
    loop 50 Hz, always
        Base->>Esp: /wheel_cmd [left_rad_s, right_rad_s]
        Esp->>Esp: PID drives motors
        Esp->>Base: /wheel_states (rad, rad/s)
        Base->>Slam: /odom + TF odom→base_link
    end
    Slam->>Slam: fuse /scan + /odom → /map, TF map→odom
```

Speeds cross the ESP32 boundary in rad/s, never m/s: wheel radius, wheel
separation and calibration live only in `rover_geometry.yaml`, so retuning
them needs no reflash (plan decision 1).

## 5. Safety: who can stop the rover

| Layer | Trigger | Result |
|---|---|---|
| Operator | `/e_stop` = `true` | twist_mux lock (priority 255): `/cmd_vel` stops until `false` |
| Link monitor | `/wheel_states` over 0.5 s old | `/link_lock` = `true`; lock also times out after 0.5 s if the monitor dies |
| Base controller | `/cmd_vel` over 0.5 s old | Sends zero `/wheel_cmd` (still at 50 Hz) |
| ESP32 watchdog | No `/wheel_cmd` for 0.5 s | Motors brake. Trips only if the base controller, agent or USB link is gone |

## 6. Frames

REP 105, no `base_footprint`:

```
map --> odom --> base_link --> left_wheel_link, right_wheel_link
                           \--> lidar_link
```

| Transform | Published by |
|---|---|
| `map` → `odom` | slam_toolbox |
| `odom` → `base_link` | base controller, from `/wheel_states` |
| `base_link` → wheels, lidar | robot_state_publisher |

## 7. Results pipeline

Scripts in `scripts/` and `src/rover_calibration/` write
`results/<area>/<run_id>.csv` with a `.json` beside it (commit SHA, config,
date, driver). README tables are generated from those files. Test protocols
are fixed in `docs/decisions.md` before any run.

| Area | Measures | Owner |
|---|---|---|
| `pid_step` | Rise time, overshoot, steady-state error | SP |
| `odom_drift` | UMBmark square error, before and after calibration | SP |
| `network` | Wi-Fi loss, round-trip p50/p95 per RMW | MM |
| link drop | Stop time when the link dies | MM (+SP present) |
| Nav2 goals | Success rate with 95% CI | ZP (sim), SP (real rover) |

## 8. Keeping this file current

Update this file in the same PR when you add or remove a node or package,
change a topic, frame or stop path, or move work between the Pi and the
laptop. The `Docs check` workflow fails a PR that changes code without
touching `README.md` or `ARCHITECTURE.md`, unless the author ticks
"Docs checked" in the PR template.
