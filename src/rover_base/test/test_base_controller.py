"""The base controller node over the local DDS, in one process."""

import math
import time
import uuid
from pathlib import Path

import pytest
import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from rclpy.parameter import Parameter
from rover_base.base_controller import BaseController
from sensor_msgs.msg import JointState
from std_msgs.msg import Float32MultiArray

GEOMETRY = (
    Path(__file__).resolve().parents[2] / 'rover_description' / 'config' / 'rover_geometry.yaml'
)


@pytest.fixture
def ros():
    rclpy.init()
    yield
    rclpy.try_shutdown()


@pytest.fixture
def rig(ros):
    # A unique namespace keeps parallel test runs on one machine apart.
    ns = f'/base_test_{uuid.uuid4().hex[:8]}'
    controller = BaseController(
        namespace=ns, parameter_overrides=[Parameter('geometry_file', value=str(GEOMETRY))]
    )
    peer = Node('peer', namespace=ns)
    got = {'wheel_cmd': [], 'odom': [], 'joint_states': []}
    peer.create_subscription(
        Float32MultiArray, 'wheel_cmd', lambda m: got['wheel_cmd'].append(list(m.data)), 10
    )
    peer.create_subscription(Odometry, 'odom', got['odom'].append, 10)
    peer.create_subscription(JointState, 'joint_states', got['joint_states'].append, 10)
    pubs = {
        'cmd_vel': peer.create_publisher(Twist, 'cmd_vel', 10),
        'wheel_states': peer.create_publisher(JointState, 'wheel_states', 10),
    }
    executor = SingleThreadedExecutor()
    executor.add_node(controller)
    executor.add_node(peer)

    def spin(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            executor.spin_once(timeout_sec=0.01)

    yield controller, pubs, got, spin
    executor.shutdown()
    controller.destroy_node()
    peer.destroy_node()


def test_wheel_cmd_follows_cmd_vel_then_drops_to_zero(rig):
    controller, pubs, got, spin = rig
    spin(0.5)  # discovery
    cmd = Twist()
    cmd.linear.x = 0.2
    pubs['cmd_vel'].publish(cmd)
    spin(0.2)
    moving = [c for c in got['wheel_cmd'] if c[0] > 0]
    assert moving, 'no non-zero /wheel_cmd after /cmd_vel'
    expected = 0.2 / controller.geom.left_radius_m
    assert moving[-1][0] == pytest.approx(expected, rel=1e-5)
    assert moving[-1][1] == pytest.approx(expected, rel=1e-5)

    spin(0.8)  # well past the 0.5 s timeout
    got['wheel_cmd'].clear()
    spin(0.2)
    assert got['wheel_cmd'], '/wheel_cmd stopped publishing'
    assert all(c == [0.0, 0.0] for c in got['wheel_cmd'])


def wheel_states(names, positions, velocities=()):
    msg = JointState()
    msg.name = list(names)
    msg.position = [float(p) for p in positions]
    msg.velocity = [float(v) for v in velocities]
    return msg


def test_odometry_from_wheel_positions(rig):
    controller, pubs, got, spin = rig
    spin(0.5)
    # Joint order swapped on purpose: the node must look the joints up by name.
    names = ['right_wheel_joint', 'left_wheel_joint']
    pubs['wheel_states'].publish(wheel_states(names, [5.0, 3.0]))  # reference only
    spin(0.2)
    assert not got['odom'], 'the first /wheel_states must only set the reference'
    pubs['wheel_states'].publish(
        wheel_states(names, [5.0 + 2 * math.pi, 3.0 + 2 * math.pi], [1.0, 1.0])
    )
    spin(0.3)

    assert got['odom'], 'no /odom'
    odom = got['odom'][-1]
    assert odom.header.frame_id == 'odom' and odom.child_frame_id == 'base_link'
    r = controller.geom.left_radius_m
    assert odom.pose.pose.position.x == pytest.approx(2 * math.pi * r)
    assert odom.pose.pose.position.y == pytest.approx(0.0)
    assert odom.twist.twist.linear.x == pytest.approx(r)  # 1 rad/s on both wheels

    js = got['joint_states'][-1]
    assert list(js.name) == ['left_wheel_joint', 'right_wheel_joint']
    assert list(js.position) == pytest.approx([3.0 + 2 * math.pi, 5.0 + 2 * math.pi])
