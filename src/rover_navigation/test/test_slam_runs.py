"""slam.launch.py really brings slam_toolbox up and maps a room.

No Gazebo: a fake robot turns slowly on the spot in the middle of a rectangular
room. It publishes the odom->base_link TF (as the base controller would),
base_link->lidar_link (as the URDF would) and a synthetic scan of the room.
This catches the lifecycle pitfall (slam_toolbox started but never activated)
and frame or topic mismatches between the params and the plan.

The robot turns because slam_toolbox only takes a new scan after the robot has
moved (minimum_travel_distance/heading); a single scan leaves wall cells with
too few hits to count as occupied.
"""

import math
import os
import signal
import subprocess
import time

import pytest

rclpy = pytest.importorskip('rclpy')

from geometry_msgs.msg import TransformStamped  # noqa: E402
from nav_msgs.msg import OccupancyGrid  # noqa: E402
from rclpy.executors import SingleThreadedExecutor  # noqa: E402
from rclpy.node import Node  # noqa: E402
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy  # noqa: E402
from sensor_msgs.msg import LaserScan  # noqa: E402
from tf2_ros import (  # noqa: E402
    Buffer,
    StaticTransformBroadcaster,
    TransformBroadcaster,
    TransformListener,
)

ROOM_HALF_X = 2.0  # a 4 m x 3 m room centred on the robot
ROOM_HALF_Y = 1.5
SAMPLES = 360
LIDAR_HEIGHT = 0.12
TURN_RATE = 0.5  # rad/s, on the spot
WALLS = {'north', 'south', 'east', 'west'}


def wall_distance(angle):
    """Distance from the room centre to the wall along a ray at a world angle."""
    c, s = math.cos(angle), math.sin(angle)
    tx = ROOM_HALF_X / abs(c) if abs(c) > 1e-9 else math.inf
    ty = ROOM_HALF_Y / abs(s) if abs(s) > 1e-9 else math.inf
    return min(tx, ty)


def classify_occupied(grid):
    """Walls the occupied cells lie on, and any occupied cells that are on no wall.

    map, odom and base_link start together and the robot only turns, so map
    coordinates are room coordinates.
    """
    res = grid.info.resolution
    ox, oy = grid.info.origin.position.x, grid.info.origin.position.y
    width = grid.info.width
    tol = 2 * res
    walls, stray, n_occupied = set(), [], 0
    for i, v in enumerate(grid.data):
        if v != 100:
            continue
        n_occupied += 1
        x = ox + (i % width + 0.5) * res
        y = oy + (i // width + 0.5) * res
        on_x_wall = abs(abs(x) - ROOM_HALF_X) <= tol and abs(y) <= ROOM_HALF_Y + tol
        on_y_wall = abs(abs(y) - ROOM_HALF_Y) <= tol and abs(x) <= ROOM_HALF_X + tol
        if on_x_wall:
            walls.add('east' if x > 0 else 'west')
        if on_y_wall:
            walls.add('north' if y > 0 else 'south')
        if not (on_x_wall or on_y_wall):
            stray.append((round(x, 2), round(y, 2)))
    return walls, stray, n_occupied


class FakeRobot(Node):
    def __init__(self, domain_tag):
        super().__init__(f'fake_robot_{domain_tag}')
        self._t0 = self.get_clock().now()
        self._scan_pub = self.create_publisher(LaserScan, 'scan', 10)
        self._tf = TransformBroadcaster(self)
        StaticTransformBroadcaster(self).sendTransform(
            self._transform('base_link', 'lidar_link', z=LIDAR_HEIGHT)
        )
        self.create_timer(0.02, self._publish_odom_tf)
        self.create_timer(0.1, self._publish_scan)
        self.maps = []
        latched = QoSProfile(
            depth=1,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )
        self.create_subscription(OccupancyGrid, 'map', self.maps.append, latched)
        self.tf_buffer = Buffer()
        self._tf_listener = TransformListener(self.tf_buffer, self)

    def _yaw(self, stamp):
        return TURN_RATE * (stamp - self._t0).nanoseconds * 1e-9

    def _transform(self, parent, child, z=0.0, yaw=0.0, stamp=None):
        t = TransformStamped()
        t.header.stamp = (stamp or self.get_clock().now()).to_msg()
        t.header.frame_id = parent
        t.child_frame_id = child
        t.transform.translation.z = z
        t.transform.rotation.z = math.sin(yaw / 2)
        t.transform.rotation.w = math.cos(yaw / 2)
        return t

    def _publish_odom_tf(self):
        now = self.get_clock().now()
        self._tf.sendTransform(self._transform('odom', 'base_link', yaw=self._yaw(now), stamp=now))

    def _publish_scan(self):
        now = self.get_clock().now()
        yaw = self._yaw(now)
        # Same stamp for the scan and a TF sample, so the lookup needs no extrapolation.
        self._tf.sendTransform(self._transform('odom', 'base_link', yaw=yaw, stamp=now))
        scan = LaserScan()
        scan.header.stamp = now.to_msg()
        scan.header.frame_id = 'lidar_link'
        scan.angle_min = -math.pi
        scan.angle_increment = 2 * math.pi / SAMPLES
        scan.angle_max = scan.angle_min + scan.angle_increment * (SAMPLES - 1)
        scan.scan_time = 0.1
        scan.range_min = 0.15
        scan.range_max = 12.0
        scan.ranges = [
            wall_distance(yaw + scan.angle_min + i * scan.angle_increment) for i in range(SAMPLES)
        ]
        self._scan_pub.publish(scan)


@pytest.fixture
def isolated_domain(monkeypatch):
    # A domain of its own, so parallel CI jobs or other tests can't cross-talk.
    domain = str(100 + os.getpid() % 100)
    monkeypatch.setenv('ROS_DOMAIN_ID', domain)
    return domain


def test_slam_toolbox_maps_the_room(isolated_domain):
    launch = subprocess.Popen(
        ['ros2', 'launch', 'rover_navigation', 'slam.launch.py', 'use_sim_time:=false'],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        start_new_session=True,
    )
    rclpy.init()
    robot = FakeRobot(isolated_domain)
    executor = SingleThreadedExecutor()
    executor.add_node(robot)
    has_map_to_odom = False
    walls = set()
    try:
        deadline = time.monotonic() + 90.0
        while time.monotonic() < deadline and not (walls == WALLS and has_map_to_odom):
            executor.spin_once(timeout_sec=0.1)
            has_map_to_odom = has_map_to_odom or robot.tf_buffer.can_transform(
                'map', 'odom', rclpy.time.Time()
            )
            if robot.maps:
                walls, _, _ = classify_occupied(robot.maps[-1])
            assert launch.poll() is None, 'slam.launch.py exited early'
    finally:
        executor.shutdown()
        robot.destroy_node()
        rclpy.try_shutdown()
        os.killpg(launch.pid, signal.SIGINT)
        try:
            output, _ = launch.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(launch.pid, signal.SIGKILL)
            output, _ = launch.communicate()

    assert robot.maps, f'no /map within 90 s. Launch output:\n{output[-4000:]}'
    assert has_map_to_odom, 'no map->odom transform from slam_toolbox'
    grid = robot.maps[-1]
    assert grid.header.frame_id == 'map'
    assert grid.info.resolution == pytest.approx(0.05)
    walls, stray, n_occupied = classify_occupied(grid)
    assert walls == WALLS, f'walls in the map: {sorted(walls)}'
    assert not stray, f'occupied cells off the walls: {stray[:10]}'
    free = sum(1 for v in grid.data if v == 0)
    assert free > n_occupied, 'the room interior should be mapped as free space'
