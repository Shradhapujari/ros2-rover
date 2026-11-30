"""slam_toolbox parameters and launch file: frames, topics and the lifecycle include."""

import importlib.util
from pathlib import Path

import pytest
import yaml

PKG = Path(__file__).resolve().parents[1]
PARAMS = PKG / 'config' / 'slam_toolbox.yaml'
LAUNCH = PKG / 'launch' / 'slam.launch.py'


@pytest.fixture(scope='module')
def params():
    return yaml.safe_load(PARAMS.read_text())['slam_toolbox']['ros__parameters']


def test_frames_and_topics_follow_the_plan(params):
    assert params['map_frame'] == 'map'
    assert params['odom_frame'] == 'odom'
    assert params['base_frame'] == 'base_link'  # no base_footprint (plan 7.2)
    assert params['scan_topic'] == '/scan'
    assert params['mode'] == 'mapping'


def test_laser_range_is_sane(params):
    assert 0 <= params['min_laser_range'] < params['max_laser_range']
    assert params['resolution'] > 0


def test_no_sim_time_in_the_params_file(params):
    # use_sim_time comes from the launch argument, so one file serves sim and rover.
    assert 'use_sim_time' not in params


def load_launch():
    pytest.importorskip('launch_ros')
    spec = importlib.util.spec_from_file_location('slam_launch', LAUNCH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.generate_launch_description()


def test_launch_declares_its_arguments_and_includes_slam_toolbox():
    ld = load_launch()
    from launch.actions import IncludeLaunchDescription

    assert {a.name for a in ld.get_launch_arguments()} >= {'use_sim_time', 'slam_params_file'}
    # One include of slam_toolbox's own lifecycle launch, no plain Node.
    # test_slam_runs.py checks that it really comes up and publishes /map.
    assert sum(isinstance(e, IncludeLaunchDescription) for e in ld.entities) == 1
    assert 'online_async_launch.py' in LAUNCH.read_text()
