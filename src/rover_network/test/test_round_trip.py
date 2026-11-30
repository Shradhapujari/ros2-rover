"""Runs rtt_probe against rtt_echo in one process over the local DDS."""

import csv
import json
import time
import uuid

import pytest
import rclpy
from rclpy.executors import SingleThreadedExecutor
from rclpy.parameter import Parameter
from rover_network.rtt_echo import RttEcho
from rover_network.rtt_probe import RttProbe


@pytest.fixture
def ros():
    rclpy.init()
    yield
    rclpy.try_shutdown()


@pytest.mark.parametrize('msg', ['twist', 'scan'])
def test_every_message_comes_back(ros, tmp_path, msg):
    # A unique namespace keeps parallel test runs on one machine apart.
    namespace = f'/rtt_test_{uuid.uuid4().hex[:8]}'
    params = [Parameter('msg', value=msg)]
    echo = RttEcho(namespace=namespace, parameter_overrides=params)
    probe = RttProbe(
        namespace=namespace,
        parameter_overrides=params
        + [
            Parameter('rate_hz', value=50.0),
            Parameter('duration_s', value=1.0),
            Parameter('drain_s', value=0.5),
            Parameter('output_dir', value=str(tmp_path)),
            Parameter('driver', value='test'),
        ],
    )
    executor = SingleThreadedExecutor()
    executor.add_node(echo)
    executor.add_node(probe)
    deadline = time.monotonic() + 30.0
    while not probe.done and time.monotonic() < deadline:
        executor.spin_once(timeout_sec=0.1)
    executor.shutdown()
    echo.destroy_node()
    probe.destroy_node()

    assert probe.ok, 'the probe did not finish'
    with probe.csv_path.open() as f:
        row = next(csv.DictReader(f))
    assert row['msg'] == msg
    # 50 Hz for 1 s; timer start-up can cost a message or two.
    assert int(row['sent']) >= 45
    assert int(row['received']) == int(row['sent'])
    assert float(row['rtt_p50_ms']) > 0
    meta = json.loads(probe.csv_path.with_suffix('.json').read_text())
    assert meta['driver'] == 'test'
    assert meta['params']['msg'] == msg
