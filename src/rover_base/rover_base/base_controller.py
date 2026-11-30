"""Base controller: /cmd_vel to /wheel_cmd, and /wheel_states to /odom, TF and /joint_states.

Runs the same on the rover (ESP32 publishes /wheel_states) and in Gazebo (the
JointStatePublisher is bridged to /wheel_states), plan decisions 1 and 5.

    ros2 run rover_base base_controller
    ros2 run rover_base base_controller --ros-args -p geometry_file:=/path/rover_geometry.yaml
"""

from pathlib import Path

import rclpy
from geometry_msgs.msg import TransformStamped, Twist
from nav_msgs.msg import Odometry
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import JointState
from std_msgs.msg import Float32MultiArray
from tf2_ros import TransformBroadcaster

from rover_base.kinematics import (
    Pose2D,
    body_twist,
    integrate,
    load_geometry,
    wheel_speeds,
    yaw_to_quaternion,
)

LEFT_JOINT = 'left_wheel_joint'
RIGHT_JOINT = 'right_wheel_joint'


def default_geometry_file() -> str:
    from ament_index_python.packages import get_package_share_directory

    return str(
        Path(get_package_share_directory('rover_description')) / 'config' / 'rover_geometry.yaml'
    )


class BaseController(Node):
    def __init__(self, **kwargs):
        super().__init__('base_controller', **kwargs)
        geometry_file = (
            self.declare_parameter('geometry_file', '').value or default_geometry_file()
        )
        rate_hz = self.declare_parameter('cmd_rate_hz', 50.0).value
        self._cmd_timeout = Duration(seconds=self.declare_parameter('cmd_timeout_s', 0.5).value)
        self._odom_frame = self.declare_parameter('odom_frame', 'odom').value
        self._base_frame = self.declare_parameter('base_frame', 'base_link').value
        self._publish_tf = self.declare_parameter('publish_tf', True).value

        self.geom = load_geometry(geometry_file)
        self.get_logger().info(f'geometry from {geometry_file}: {self.geom}')

        self._last_cmd = None  # (Twist, Time received) on the node's clock
        self._last_wheels = None  # (left_rad, right_rad, Time) of the previous /wheel_states
        self.pose = Pose2D()

        self._wheel_cmd_pub = self.create_publisher(Float32MultiArray, 'wheel_cmd', 10)
        self._odom_pub = self.create_publisher(Odometry, 'odom', 10)
        self._joint_pub = self.create_publisher(JointState, 'joint_states', 10)
        self._tf = TransformBroadcaster(self) if self._publish_tf else None
        self.create_subscription(Twist, 'cmd_vel', self._on_cmd_vel, 10)
        self.create_subscription(JointState, 'wheel_states', self._on_wheel_states, 10)
        self.create_timer(1.0 / rate_hz, self._send_wheel_cmd)

    # Command path -------------------------------------------------------------

    def _on_cmd_vel(self, msg: Twist):
        self._last_cmd = (msg, self.get_clock().now())

    def wheel_command(self) -> tuple[float, float]:
        """Wheel speeds for the latest /cmd_vel, or zeros once it is older than the timeout."""
        if self._last_cmd is None:
            return 0.0, 0.0
        msg, received = self._last_cmd
        if self.get_clock().now() - received > self._cmd_timeout:
            return 0.0, 0.0
        return wheel_speeds(msg.linear.x, msg.angular.z, self.geom)

    def _send_wheel_cmd(self):
        left, right = self.wheel_command()
        self._wheel_cmd_pub.publish(Float32MultiArray(data=[float(left), float(right)]))

    # Odometry path ------------------------------------------------------------

    def _on_wheel_states(self, msg: JointState):
        try:
            i_left = msg.name.index(LEFT_JOINT)
            i_right = msg.name.index(RIGHT_JOINT)
            left, right = msg.position[i_left], msg.position[i_right]
        except (ValueError, IndexError):
            self.get_logger().warn(
                'wheel_states without both wheel positions', throttle_duration_sec=5.0
            )
            return

        stamp = Time.from_msg(msg.header.stamp)
        if stamp.nanoseconds == 0:
            stamp = self.get_clock().now()

        if self._last_wheels is None:
            # The first message only sets the reference positions.
            self._last_wheels = (left, right, stamp)
            return
        prev_left, prev_right, prev_stamp = self._last_wheels
        self._last_wheels = (left, right, stamp)
        self.pose = integrate(self.pose, left - prev_left, right - prev_right, self.geom)

        if len(msg.velocity) > max(i_left, i_right):
            v, w = body_twist(msg.velocity[i_left], msg.velocity[i_right], self.geom)
        else:
            dt = (stamp - prev_stamp).nanoseconds * 1e-9
            v, w = body_twist(
                (left - prev_left) / dt if dt > 0 else 0.0,
                (right - prev_right) / dt if dt > 0 else 0.0,
                self.geom,
            )

        self._publish_odometry(stamp, v, w)
        self._publish_joint_states(msg, i_left, i_right, stamp)

    def _publish_odometry(self, stamp: Time, v: float, w: float):
        qx, qy, qz, qw = yaw_to_quaternion(self.pose.theta)
        odom = Odometry()
        odom.header.stamp = stamp.to_msg()
        odom.header.frame_id = self._odom_frame
        odom.child_frame_id = self._base_frame
        odom.pose.pose.position.x = self.pose.x
        odom.pose.pose.position.y = self.pose.y
        odom.pose.pose.orientation.x = qx
        odom.pose.pose.orientation.y = qy
        odom.pose.pose.orientation.z = qz
        odom.pose.pose.orientation.w = qw
        odom.twist.twist.linear.x = v
        odom.twist.twist.angular.z = w
        self._odom_pub.publish(odom)

        if self._tf is not None:
            t = TransformStamped()
            t.header = odom.header
            t.child_frame_id = self._base_frame
            t.transform.translation.x = self.pose.x
            t.transform.translation.y = self.pose.y
            t.transform.rotation = odom.pose.pose.orientation
            self._tf.sendTransform(t)

    def _publish_joint_states(self, msg: JointState, i_left: int, i_right: int, stamp: Time):
        js = JointState()
        js.header.stamp = stamp.to_msg()
        js.name = [LEFT_JOINT, RIGHT_JOINT]
        js.position = [msg.position[i_left], msg.position[i_right]]
        if len(msg.velocity) > max(i_left, i_right):
            js.velocity = [msg.velocity[i_left], msg.velocity[i_right]]
        self._joint_pub.publish(js)


def main(args=None):
    rclpy.init(args=args)
    node = BaseController()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
