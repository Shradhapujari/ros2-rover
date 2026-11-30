"""Probe node for the round-trip test (plan task MM-6, protocol in plan section 6).

Sends numbered messages on rtt/ping at a fixed rate; rtt_echo on the other
machine sends each one back on rtt/pong. Round-trip times are measured on this
machine's clock only, so the two clocks need not agree. A message that never
comes back counts as lost. Writes results/network/<run_id>.csv and .json
(plan section 7.4).

    ros2 run rover_network rtt_probe --ros-args -p msg:=twist -p rate_hz:=50.0 \
        -p duration_s:=300.0 -p run:=1 -p driver:=MM

Parameters:
    msg              twist (TwistStamped) or scan (LaserScan); echo must match
    rate_hz          send rate
    duration_s       how long to send
    drain_s          wait after the last send for late replies
    scan_points      ranges per scan; 720 is a placeholder until the real
                     lidar's scan size is measured (ZP-7)
    reliability      reliable or best_effort; echo must match
    run              run number, the first CSV column
    driver           initials of the person running the test
    notes            free text for the .json file
    output_dir       where the results go (default results/network)
    wait_for_echo_s  give up if no echo is found within this time
"""

import sys
import time
from datetime import UTC, datetime

import rclpy
from rclpy.node import Node

from rover_network.rtt_common import make_message, make_qos, message_type
from rover_network.rtt_results import git_commit, summarise, write_results


class RttProbe(Node):
    def __init__(self, **kwargs):
        super().__init__('rtt_probe', **kwargs)

        def param(name, default):
            return self.declare_parameter(name, default).value

        self.msg_name = param('msg', 'twist')
        self.rate_hz = float(param('rate_hz', 50.0))
        self.duration_s = float(param('duration_s', 300.0))
        self.drain_s = float(param('drain_s', 2.0))
        self.scan_points = int(param('scan_points', 720))
        self.reliability = param('reliability', 'reliable')
        self.run = int(param('run', 1))
        self.driver = param('driver', '')
        self.notes = param('notes', '')
        self.output_dir = param('output_dir', 'results/network')
        self.wait_for_echo_s = float(param('wait_for_echo_s', 30.0))
        if self.rate_hz <= 0 or self.duration_s <= 0:
            raise ValueError('rate_hz and duration_s must be positive')

        msg_type = message_type(self.msg_name)
        qos = make_qos(self.reliability)
        self._pub = self.create_publisher(msg_type, 'rtt/ping', qos)
        self.create_subscription(msg_type, 'rtt/pong', self._on_pong, qos)
        self._msg = make_message(self.msg_name, self.scan_points)

        self._sent_at = {}  # sequence number -> time.monotonic_ns() at send
        self._rtts_ms = []
        self._seq = 0
        self._send_timer = None
        self._started = time.monotonic()
        self.done = False
        self.ok = False
        self.csv_path = None
        # Start only once rtt_echo is connected both ways, so discovery time
        # does not count as loss.
        self._wait_timer = self.create_timer(0.1, self._wait_for_echo)
        self.get_logger().info(f'waiting for rtt_echo ({self.msg_name}, {self.reliability})')

    def _echo_connected(self):
        return self._pub.get_subscription_count() > 0 and self.count_publishers('rtt/pong') > 0

    def _wait_for_echo(self):
        if self._echo_connected():
            self._wait_timer.cancel()
            self.get_logger().info(
                f'sending {self.msg_name} at {self.rate_hz} Hz for {self.duration_s} s'
            )
            self._send_started = time.monotonic()
            self._send_timer = self.create_timer(1.0 / self.rate_hz, self._send)
        elif time.monotonic() - self._started > self.wait_for_echo_s:
            self._wait_timer.cancel()
            self.get_logger().error(f'no rtt_echo found within {self.wait_for_echo_s} s')
            self.done = True

    def _send(self):
        if time.monotonic() - self._send_started >= self.duration_s:
            self._send_timer.cancel()
            self._drain_timer = self.create_timer(self.drain_s, self._finish)
            return
        self._seq += 1
        self._msg.header.frame_id = str(self._seq)
        self._msg.header.stamp = self.get_clock().now().to_msg()
        self._sent_at[self._seq] = time.monotonic_ns()
        self._pub.publish(self._msg)

    def _on_pong(self, msg):
        now = time.monotonic_ns()
        try:
            seq = int(msg.header.frame_id)
        except ValueError:
            return
        sent = self._sent_at.pop(seq, None)  # pop: a duplicate counts once
        if sent is not None:
            self._rtts_ms.append((now - sent) / 1e6)

    def _finish(self):
        self._drain_timer.cancel()
        rmw = rclpy.get_rmw_implementation_identifier()
        row = summarise(self.run, rmw, self.msg_name, self.rate_hz, self._seq, self._rtts_ms)
        date = datetime.now(UTC)
        run_id = f'{date:%Y%m%dT%H%M%SZ}-{rmw}-{self.msg_name}-run{self.run}'
        meta = {
            'commit': git_commit(),
            'config': None,
            'date': date.isoformat(timespec='seconds'),
            'driver': self.driver,
            'notes': self.notes,
            'params': {
                'msg': self.msg_name,
                'rate_hz': self.rate_hz,
                'duration_s': self.duration_s,
                'drain_s': self.drain_s,
                'scan_points': self.scan_points if self.msg_name == 'scan' else None,
                'reliability': self.reliability,
            },
        }
        self.csv_path, _ = write_results(self.output_dir, run_id, row, meta)
        lost = row['sent'] - row['received']
        self.get_logger().info(
            f'sent {row["sent"]}, received {row["received"]}, lost {lost}, '
            f'p50 {row["rtt_p50_ms"]} ms, p95 {row["rtt_p95_ms"]} ms -> {self.csv_path}'
        )
        self.ok = True
        self.done = True


def main(args=None):
    rclpy.init(args=args)
    node = RttProbe()
    try:
        while rclpy.ok() and not node.done:
            rclpy.spin_once(node, timeout_sec=0.1)
    except KeyboardInterrupt:
        pass
    finally:
        ok = node.ok
        node.destroy_node()
        rclpy.try_shutdown()
    sys.exit(0 if ok else 1)
