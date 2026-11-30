"""Message types and QoS shared by rtt_probe and rtt_echo."""

from geometry_msgs.msg import TwistStamped
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import LaserScan

# Test messages, sized like the rover's real traffic. A header carries the
# sequence number (frame_id) and the send time.
MESSAGES = {
    'twist': TwistStamped,  # a velocity command, as on /cmd_vel
    'scan': LaserScan,  # a lidar scan, as on /scan
}
RELIABILITY = {
    'reliable': ReliabilityPolicy.RELIABLE,
    'best_effort': ReliabilityPolicy.BEST_EFFORT,
}


def message_type(name):
    try:
        return MESSAGES[name]
    except KeyError:
        raise ValueError(f'msg must be one of {sorted(MESSAGES)}, got {name!r}') from None


def make_qos(reliability):
    try:
        policy = RELIABILITY[reliability]
    except KeyError:
        raise ValueError(
            f'reliability must be one of {sorted(RELIABILITY)}, got {reliability!r}'
        ) from None
    return QoSProfile(depth=10, reliability=policy)


def make_message(name, scan_points):
    """Return a message of the given kind; scan_points sets a scan's size."""
    msg = message_type(name)()
    if name == 'scan':
        msg.ranges = [0.0] * scan_points
    return msg
