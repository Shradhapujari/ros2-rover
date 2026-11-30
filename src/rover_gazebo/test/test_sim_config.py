"""The world, the bridge and the robot's Gazebo tags agree with each other and the plan.

Runs without Gazebo: it only reads the files. Driving the sim is checked by hand
(ZP-2) and later by the headless smoke test (ZP-6).
"""

import importlib.util
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import xacro
import yaml

PKG = Path(__file__).resolve().parents[1]
WORLD = PKG / 'worlds' / 'rover_room.sdf'
BRIDGE = PKG / 'config' / 'gz_bridge.yaml'
LAUNCH = PKG / 'launch' / 'gazebo.launch.py'
DESCRIPTION = PKG.parent / 'rover_description'

# Plan decision 5: only these cross the bridge; /odom, TF and /joint_states come
# from the base controller.
EXPECTED_BRIDGE = {
    'clock': ('rosgraph_msgs/msg/Clock', 'gz.msgs.Clock', 'GZ_TO_ROS'),
    'cmd_vel': ('geometry_msgs/msg/Twist', 'gz.msgs.Twist', 'ROS_TO_GZ'),
    'wheel_states': ('sensor_msgs/msg/JointState', 'gz.msgs.Model', 'GZ_TO_ROS'),
    'scan': ('sensor_msgs/msg/LaserScan', 'gz.msgs.LaserScan', 'GZ_TO_ROS'),
}


@pytest.fixture(scope='module')
def bridge():
    return {e['ros_topic_name']: e for e in yaml.safe_load(BRIDGE.read_text())}


@pytest.fixture(scope='module')
def robot():
    xml = xacro.process_file(str(DESCRIPTION / 'urdf' / 'rover.urdf.xacro')).toxml()
    return ET.fromstring(xml)


@pytest.fixture(scope='module')
def geometry():
    return yaml.safe_load((DESCRIPTION / 'config' / 'rover_geometry.yaml').read_text())


def plugin(robot, name):
    found = [p for p in robot.iter('plugin') if p.get('name') == name]
    assert len(found) == 1, f'expected one {name} plugin'
    return found[0]


def test_world_loads_the_systems_the_sim_needs():
    world = ET.parse(WORLD).getroot().find('world')
    systems = {p.get('name'): p for p in world.findall('plugin')}
    for name in ('Physics', 'SceneBroadcaster', 'UserCommands', 'Sensors'):
        assert f'gz::sim::systems::{name}' in systems
    assert systems['gz::sim::systems::Sensors'].findtext('render_engine') == 'ogre2'


def test_world_obstacles_are_static_and_on_the_floor():
    world = ET.parse(WORLD).getroot().find('world')
    models = world.findall('model')
    assert len(models) >= 5  # ground, walls and obstacles
    for model in models:
        assert model.findtext('static') == 'true', model.get('name')
        if model.get('name') == 'ground_plane':
            continue
        z = float(model.findtext('pose').split()[2])
        height = float(model.find('.//collision/geometry/box/size').text.split()[2])
        assert z == pytest.approx(height / 2), model.get('name')


def test_bridge_has_exactly_the_planned_topics(bridge):
    assert set(bridge) == set(EXPECTED_BRIDGE)
    for topic, (ros_type, gz_type, direction) in EXPECTED_BRIDGE.items():
        entry = bridge[topic]
        assert (entry['ros_type_name'], entry['gz_type_name'], entry['direction']) == (
            ros_type,
            gz_type,
            direction,
        )


def test_diff_drive_odometry_is_not_bridged(robot, bridge):
    dd = plugin(robot, 'gz::sim::systems::DiffDrive')
    gz_topics = {e['gz_topic_name'] for e in bridge.values()}
    assert dd.findtext('odom_topic') not in gz_topics
    assert dd.findtext('tf_topic') not in gz_topics
    assert dd.findtext('topic') == bridge['cmd_vel']['gz_topic_name']


def test_diff_drive_uses_the_shared_geometry(robot, geometry):
    dd = plugin(robot, 'gz::sim::systems::DiffDrive')
    assert dd.findtext('left_joint') == 'left_wheel_joint'
    assert dd.findtext('right_joint') == 'right_wheel_joint'
    assert float(dd.findtext('wheel_radius')) == pytest.approx(geometry['wheel_radius_m'])
    assert float(dd.findtext('wheel_separation')) == pytest.approx(geometry['wheel_separation_m'])


def test_wheel_states_come_from_the_joint_state_publisher(robot, bridge):
    jsp = plugin(robot, 'gz::sim::systems::JointStatePublisher')
    assert jsp.findtext('topic') == bridge['wheel_states']['gz_topic_name']
    assert [j.text for j in jsp.findall('joint_name')] == ['left_wheel_joint', 'right_wheel_joint']


def test_lidar_publishes_scan_in_lidar_link(robot, bridge):
    sensors = [s for s in robot.iter('sensor') if s.get('type') == 'gpu_lidar']
    assert len(sensors) == 1
    lidar = sensors[0]
    assert lidar.findtext('gz_frame_id') == 'lidar_link'
    assert lidar.findtext('topic') == bridge['scan']['gz_topic_name']


def test_launch_file_builds():
    pytest.importorskip('launch_ros')
    spec = importlib.util.spec_from_file_location('gazebo_launch', LAUNCH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    ld = module.generate_launch_description()
    args = {a.name for a in ld.get_launch_arguments()}
    assert {'world', 'headless', 'use_sim_time'} <= args
