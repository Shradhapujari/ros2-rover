"""Kinematics and odometry maths, without ROS."""

import math
from pathlib import Path

import pytest
from rover_base.kinematics import (
    DriveGeometry,
    Pose2D,
    body_twist,
    calibrated_geometry,
    integrate,
    load_geometry,
    wheel_speeds,
    wrap_angle,
    yaw_to_quaternion,
)

R = 0.05
B = 0.2
GEOM = calibrated_geometry(R, B)


def drive(pose, left_rad, right_rad, geom=GEOM, steps=1000):
    """Integrate a constant wheel motion split into many small steps."""
    for _ in range(steps):
        pose = integrate(pose, left_rad / steps, right_rad / steps, geom)
    return pose


def test_no_calibration_is_the_nominal_geometry():
    assert GEOM == DriveGeometry(R, R, B)


def test_straight_line():
    wl, wr = wheel_speeds(0.5, 0.0, GEOM)
    assert wl == pytest.approx(10.0) and wr == pytest.approx(10.0)
    # One full turn of both wheels: forward by the circumference, no heading change.
    pose = integrate(Pose2D(), 2 * math.pi, 2 * math.pi, GEOM)
    assert pose.x == pytest.approx(2 * math.pi * R)
    assert pose.y == pytest.approx(0.0)
    assert pose.theta == pytest.approx(0.0)


def test_turn_on_the_spot():
    wl, wr = wheel_speeds(0.0, 1.0, GEOM)
    assert wl == pytest.approx(-wr)
    assert wr == pytest.approx(B / 2 / R)
    # Each wheel travels a quarter of the circle of diameter B: a 90 degree left turn.
    quarter = (math.pi * B / 4) / R
    pose = integrate(Pose2D(), -quarter, quarter, GEOM)
    assert (pose.x, pose.y) == pytest.approx((0.0, 0.0))
    assert pose.theta == pytest.approx(math.pi / 2)


def test_arc_ends_on_the_circle():
    v, w = 0.3, 0.6  # radius 0.5 m, left turn
    wl, wr = wheel_speeds(v, w, GEOM)
    t = (math.pi / 2) / w  # a quarter circle
    pose = drive(Pose2D(), wl * t, wr * t)
    radius = v / w
    assert pose.x == pytest.approx(radius, abs=1e-6)
    assert pose.y == pytest.approx(radius, abs=1e-6)
    assert pose.theta == pytest.approx(math.pi / 2)


def test_body_twist_inverts_wheel_speeds():
    geom = calibrated_geometry(R, B, 1.02, 1.05)
    for v, w in [(0.4, 0.0), (0.0, -1.2), (0.25, 0.7), (-0.1, 0.3)]:
        assert body_twist(*wheel_speeds(v, w, geom), geom) == pytest.approx((v, w))


def test_wheel_diameter_ratio():
    geom = calibrated_geometry(R, B, wheel_diameter_ratio=1.1)
    assert geom.right_radius_m / geom.left_radius_m == pytest.approx(1.1)
    assert (geom.left_radius_m + geom.right_radius_m) / 2 == pytest.approx(R)
    # A larger right wheel needs less spin for the same ground speed.
    wl, wr = wheel_speeds(0.5, 0.0, geom)
    assert wr < wl
    pose = integrate(Pose2D(), wl, wr, geom)
    assert pose.theta == pytest.approx(0.0)


def test_wheelbase_scale():
    geom = calibrated_geometry(R, B, wheelbase_scale=1.1)
    assert geom.separation_m == pytest.approx(B * 1.1)
    # The same wheel motion turns the rover less when the effective base is wider.
    nominal = integrate(Pose2D(), -1.0, 1.0, GEOM).theta
    assert integrate(Pose2D(), -1.0, 1.0, geom).theta == pytest.approx(nominal / 1.1)


@pytest.mark.parametrize('bad', [0.0, -1.0])
def test_rejects_non_positive_values(bad):
    with pytest.raises(ValueError):
        calibrated_geometry(R, B, wheel_diameter_ratio=bad)
    with pytest.raises(ValueError):
        calibrated_geometry(bad, B)


def test_wrap_angle_and_quaternion():
    assert wrap_angle(3 * math.pi / 2) == pytest.approx(-math.pi / 2)
    assert wrap_angle(-3 * math.pi / 2) == pytest.approx(math.pi / 2)
    qx, qy, qz, qw = yaw_to_quaternion(math.pi / 2)
    assert (qx, qy) == (0.0, 0.0)
    assert qz == pytest.approx(math.sqrt(0.5)) and qw == pytest.approx(math.sqrt(0.5))


def test_load_geometry_reads_the_shared_file():
    path = (
        Path(__file__).resolve().parents[2]
        / 'rover_description'
        / 'config'
        / 'rover_geometry.yaml'
    )
    geom = load_geometry(path)
    assert geom.left_radius_m > 0 and geom.separation_m > 0


def test_load_geometry_applies_calibration(tmp_path):
    f = tmp_path / 'geom.yaml'
    f.write_text(
        'wheel_radius_m: 0.05\nwheel_separation_m: 0.2\n'
        'calibration: {wheel_diameter_ratio: 1.0, wheelbase_scale: 1.2}\n'
    )
    assert load_geometry(f) == DriveGeometry(0.05, 0.05, pytest.approx(0.24))
