"""The URDF builds, check_urdf accepts it, and it matches rover_geometry.yaml."""

import math
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import xacro
import yaml

PKG = Path(__file__).resolve().parents[1]
XACRO_FILE = PKG / 'urdf' / 'rover.urdf.xacro'
GEOMETRY_FILE = PKG / 'config' / 'rover_geometry.yaml'

# Frames named in the plan (section 7.2) and the ZP-1 task.
REQUIRED_LINKS = {
    'base_link',
    'chassis_link',
    'left_wheel_link',
    'right_wheel_link',
    'caster_link',
    'lidar_link',
}
# Fixed by the /wheel_states interface: the ESP32 and Gazebo use these names.
WHEEL_JOINTS = {'left_wheel_joint': 1.0, 'right_wheel_joint': -1.0}

GEOMETRY_KEYS = {
    'placeholder',
    'wheel_radius_m',
    'wheel_width_m',
    'wheel_separation_m',
    'chassis_length_m',
    'chassis_width_m',
    'chassis_height_m',
    'lidar_xyz_m',
    'lidar_rpy_rad',
    'calibration',
}


@pytest.fixture(scope='module')
def geometry():
    return yaml.safe_load(GEOMETRY_FILE.read_text())


@pytest.fixture(scope='module')
def urdf_xml():
    return xacro.process_file(str(XACRO_FILE)).toprettyxml(indent='  ')


@pytest.fixture(scope='module')
def robot(urdf_xml):
    return ET.fromstring(urdf_xml)


def floats(text):
    return [float(v) for v in text.split()]


def joint(robot, name):
    found = robot.find(f"joint[@name='{name}']")
    assert found is not None, f'joint {name} missing'
    return found


def test_geometry_has_plan_keys(geometry):
    assert GEOMETRY_KEYS <= geometry.keys()
    assert set(geometry['calibration']) == {'wheel_diameter_ratio', 'wheelbase_scale'}
    assert len(geometry['lidar_xyz_m']) == 3
    assert len(geometry['lidar_rpy_rad']) == 3
    # Encoder ticks belong to the firmware config only (plan 7.3).
    assert not any('tick' in key for key in geometry)


def test_check_urdf_accepts_model(urdf_xml, tmp_path):
    check_urdf = shutil.which('check_urdf')
    assert check_urdf, 'check_urdf not found: install liburdfdom-tools (rosdep does it)'
    urdf_path = tmp_path / 'rover.urdf'
    urdf_path.write_text(urdf_xml)
    result = subprocess.run(
        [check_urdf, str(urdf_path)], capture_output=True, text=True, timeout=30
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_tree_has_required_links_rooted_at_base_link(robot):
    links = {link.get('name') for link in robot.findall('link')}
    assert REQUIRED_LINKS <= links
    children = {j.find('child').get('link') for j in robot.findall('joint')}
    assert links - children == {'base_link'}
    assert 'base_footprint' not in links


def test_wheel_joints_match_geometry(robot, geometry):
    r = geometry['wheel_radius_m']
    half_sep = geometry['wheel_separation_m'] / 2
    for name, side in WHEEL_JOINTS.items():
        j = joint(robot, name)
        assert j.get('type') == 'continuous'
        assert j.find('parent').get('link') == 'base_link'
        x, y, z = floats(j.find('origin').get('xyz'))
        assert x == pytest.approx(0.0)
        assert y == pytest.approx(side * half_sep)
        # base_link is on the floor, so the axle sits one radius up.
        assert z == pytest.approx(r)
        assert floats(j.find('axis').get('xyz')) == pytest.approx([0.0, 1.0, 0.0])


def test_wheel_links_use_geometry_radius(robot, geometry):
    for side in ('left', 'right'):
        link = robot.find(f"link[@name='{side}_wheel_link']")
        for tag in ('visual', 'collision'):
            cyl = link.find(f'{tag}/geometry/cylinder')
            assert float(cyl.get('radius')) == pytest.approx(geometry['wheel_radius_m'])
            assert float(cyl.get('length')) == pytest.approx(geometry['wheel_width_m'])


def test_lidar_mount_matches_geometry(robot, geometry):
    j = joint(robot, 'lidar_joint')
    assert j.find('parent').get('link') == 'base_link'
    assert floats(j.find('origin').get('xyz')) == pytest.approx(geometry['lidar_xyz_m'])
    assert floats(j.find('origin').get('rpy')) == pytest.approx(geometry['lidar_rpy_rad'])


def test_caster_touches_floor(robot, geometry):
    j = joint(robot, 'caster_joint')
    x, _, z = floats(j.find('origin').get('xyz'))
    assert x == pytest.approx(geometry['caster_x_m'])
    assert z == pytest.approx(geometry['caster_radius_m'])


def test_every_non_root_link_has_positive_mass(robot):
    for link in robot.findall('link'):
        if link.get('name') == 'base_link':
            continue
        mass = link.find('inertial/mass')
        assert mass is not None, f'{link.get("name")} has no inertial'
        assert float(mass.get('value')) > 0
        inertia = link.find('inertial/inertia')
        for axis in ('ixx', 'iyy', 'izz'):
            value = float(inertia.get(axis))
            assert value > 0 and math.isfinite(value)
