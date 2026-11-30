"""slam.launch.py really brings slam_toolbox up: it publishes /map and map->odom.

No Gazebo: a test node publishes a synthetic scan of a rectangular room and the
odom->base_link->lidar_link transforms, as the base controller and the URDF
would. This catches the lifecycle pitfall (slam_toolbox started but never
activated) and frame or topic mismatches between the params and the plan.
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
from tf2_ros import Buffer, StaticTransformBroadcaster, TransformListener  # noqa: E402

ROOM_HALF_X = 2.0  # a 4 m x 3 m room centred on the robot
ROOM_HALF_Y = 1.5
SAMPLES = 360
LIDAR_HEIGHT = 0.12


def wall_distance(angle):
    """Distance from the room centre to the wall along a ray."""
    c, s = math.cos(angle), math.sin(angle)
    tx = ROOM_HALF_X / abs(c) if abs(c) > 1e-9 else math.inf
    ty = ROOM_HALF_Y / abs(s) if abs(s) > 1e-9 else math.inf
    return min(tx, ty)


class FakeRobot(Node):
    def __init__(self, domain_tag):
        super().__init__(f'fake_robot_{domain_tag}')
        self._scan_pub = self.create_publisher(LaserScan, 'scan', 10)
        static = StaticTransformBroadcaster(self)
        static.sendTransform(
            [self._tf('odom', 'base_link', 0.0), self._tf('base_link', 'lidar_link', LIDAR_HEIGHT)]
        )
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

    def _tf(self, parent, child, z):
        t = TransformStamped()
        t.header.stamp = self.get_clock().now().to_msg()
        t.header.frame_id = parent
        t.child_frame_id = child
        t.transform.translation.z = z
        t.transform.rotation.w = 1.0
        return t

    def _publish_scan(self):
        scan = LaserScan()
        scan.header.stamp = self.get_clock().now().to_msg()
        scan.header.frame_id = 'lidar_link'
        scan.angle_min = -math.pi
        scan.angle_increment = 2 * math.pi / SAMPLES
        scan.angle_max = scan.angle_min + scan.angle_increment * (SAMPLES - 1)
        scan.scan_time = 0.1
        scan.range_min = 0.15
        scan.range_max = 12.0
        scan.ranges = [
            wall_distance(scan.angle_min + i * scan.angle_increment) for i in range(SAMPLES)
        ]
        self._scan_pub.publish(scan)


@pytest.fixture
def isolated_domain(monkeypatch):
    # A domain of its own, so parallel CI jobs or other tests can't cross-talk.
    domain = str(100 + os.getpid() % 100)
    monkeypatch.setenv('ROS_DOMAIN_ID', domain)
    return domain


def test_slam_toolbox_publishes_a_map(isolated_domain):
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
    try:
        deadline = time.monotonic() + 60.0
        while time.monotonic() < deadline and not (robot.maps and has_map_to_odom):
            executor.spin_once(timeout_sec=0.1)
            has_map_to_odom = has_map_to_odom or robot.tf_buffer.can_transform(
                'map', 'odom', rclpy.time.Time()
            )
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

    assert robot.maps, f'no /map within 60 s. Launch output:\n{output[-4000:]}'
    assert has_map_to_odom, 'no map->odom transform from slam_toolbox'
    grid = robot.maps[-1]
    assert grid.header.frame_id == 'map'
    assert grid.info.resolution == pytest.approx(0.05)

    # The robot never moves, so map, odom and base_link coincide and the map should show
    # the synthetic room: every occupied cell on a wall, and all four walls present.
    res = grid.info.resolution
    ox, oy = grid.info.origin.position.x, grid.info.origin.position.y
    width = grid.info.width
    occupied = [
        (ox + (i % width + 0.5) * res, oy + (i // width + 0.5) * res)
        for i, v in enumerate(grid.data)
        if v == 100
    ]
    assert occupied, 'the map has no occupied cells'
    tol = 2 * res
    walls_seen = set()
    for x, y in occupied:
        on_x_wall = abs(abs(x) - ROOM_HALF_X) <= tol and abs(y) <= ROOM_HALF_Y + tol
        on_y_wall = abs(abs(y) - ROOM_HALF_Y) <= tol and abs(x) <= ROOM_HALF_X + tol
        assert on_x_wall or on_y_wall, f'occupied cell at ({x:.2f}, {y:.2f}) is not on a wall'
        if on_x_wall:
            walls_seen.add('east' if x > 0 else 'west')
        if on_y_wall:
            walls_seen.add('north' if y > 0 else 'south')
    assert walls_seen == {'north', 'south', 'east', 'west'}
    free = sum(1 for v in grid.data if v == 0)
    assert free > len(occupied), 'the room interior should be mapped as free space'
