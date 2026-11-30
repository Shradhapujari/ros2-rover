"""Differential-drive kinematics and odometry, as plain functions (no ROS).

Conventions (plan section 7.2): base_link is the midpoint between the drive
wheels, x forward, y left. Wheel speeds are in rad/s and positive spins a wheel
forward. Lengths in metres, angles in radians.
"""

import math
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class DriveGeometry:
    """Effective geometry after calibration: what the maths actually uses."""

    left_radius_m: float
    right_radius_m: float
    separation_m: float


@dataclass(frozen=True)
class Pose2D:
    x: float = 0.0
    y: float = 0.0
    theta: float = 0.0


def calibrated_geometry(
    wheel_radius_m: float,
    wheel_separation_m: float,
    wheel_diameter_ratio: float = 1.0,
    wheelbase_scale: float = 1.0,
) -> DriveGeometry:
    """Apply the SP-7 calibration factors to the nominal geometry.

    Proposed definition, to be agreed with SP in docs/interfaces.md (L-1), after
    UMBmark (Borenstein and Feng, 1996):
    - wheel_diameter_ratio E_d = D_right / D_left. The two radii are scaled so
      that their mean stays the nominal radius: r_left = r * 2 / (E_d + 1),
      r_right = r * 2 / (1 / E_d + 1).
    - wheelbase_scale E_b: the effective separation is b * E_b.
    Both 1.0 means no correction.
    """
    if wheel_radius_m <= 0 or wheel_separation_m <= 0:
        raise ValueError('wheel radius and separation must be positive')
    if wheel_diameter_ratio <= 0 or wheelbase_scale <= 0:
        raise ValueError('calibration factors must be positive')
    e_d = wheel_diameter_ratio
    return DriveGeometry(
        left_radius_m=wheel_radius_m * 2.0 / (e_d + 1.0),
        right_radius_m=wheel_radius_m * 2.0 / (1.0 / e_d + 1.0),
        separation_m=wheel_separation_m * wheelbase_scale,
    )


def load_geometry(path) -> DriveGeometry:
    """Read rover_geometry.yaml (rover_description) and apply its calibration block."""
    data = yaml.safe_load(Path(path).read_text())
    cal = data.get('calibration') or {}
    return calibrated_geometry(
        data['wheel_radius_m'],
        data['wheel_separation_m'],
        cal.get('wheel_diameter_ratio', 1.0),
        cal.get('wheelbase_scale', 1.0),
    )


def wheel_speeds(v: float, w: float, geom: DriveGeometry) -> tuple[float, float]:
    """Body twist (v m/s forward, w rad/s left turn) to (left, right) wheel rad/s."""
    half = geom.separation_m / 2.0
    return (v - w * half) / geom.left_radius_m, (v + w * half) / geom.right_radius_m


def body_twist(left_rad_s: float, right_rad_s: float, geom: DriveGeometry) -> tuple[float, float]:
    """(left, right) wheel rad/s to body twist (v m/s, w rad/s). Inverse of wheel_speeds."""
    s_left = left_rad_s * geom.left_radius_m
    s_right = right_rad_s * geom.right_radius_m
    return (s_left + s_right) / 2.0, (s_right - s_left) / geom.separation_m


def integrate(pose: Pose2D, d_left_rad: float, d_right_rad: float, geom: DriveGeometry) -> Pose2D:
    """Advance the pose by one step of wheel rotation (position changes, not speeds).

    Uses the heading at the middle of the step, which is exact for a straight
    line or a turn on the spot and second-order accurate on an arc.
    """
    d_left = d_left_rad * geom.left_radius_m
    d_right = d_right_rad * geom.right_radius_m
    d_centre = (d_left + d_right) / 2.0
    d_theta = (d_right - d_left) / geom.separation_m
    mid = pose.theta + d_theta / 2.0
    return Pose2D(
        x=pose.x + d_centre * math.cos(mid),
        y=pose.y + d_centre * math.sin(mid),
        theta=wrap_angle(pose.theta + d_theta),
    )


def wrap_angle(a: float) -> float:
    """Wrap to [-pi, pi)."""
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def yaw_to_quaternion(yaw: float) -> tuple[float, float, float, float]:
    """(x, y, z, w) for a rotation about z."""
    return 0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0)
