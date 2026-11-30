"""Echo node for the round-trip test: republishes rtt/ping on rtt/pong.

Run it on the other machine (the Pi) with the same msg and reliability as
rtt_probe:

    ros2 run rover_network rtt_echo --ros-args -p msg:=twist
"""

import rclpy
from rclpy.node import Node

from rover_network.rtt_common import make_qos, message_type


class RttEcho(Node):
    def __init__(self, **kwargs):
        super().__init__('rtt_echo', **kwargs)
        msg = self.declare_parameter('msg', 'twist').value
        reliability = self.declare_parameter('reliability', 'reliable').value
        msg_type = message_type(msg)
        qos = make_qos(reliability)
        self._pub = self.create_publisher(msg_type, 'rtt/pong', qos)
        self.create_subscription(msg_type, 'rtt/ping', self._pub.publish, qos)
        self.get_logger().info(f'echoing {msg} messages ({reliability})')


def main(args=None):
    rclpy.init(args=args)
    node = RttEcho()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
