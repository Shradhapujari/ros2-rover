"""Gazebo Harmonic with the rover: world, spawn, ros_gz bridge, robot_state_publisher.

    ros2 launch rover_gazebo gazebo.launch.py                 # with the Gazebo window
    ros2 launch rover_gazebo gazebo.launch.py headless:=true  # server only (CI, no GPU)

Teleop in another terminal (it publishes Twist on /cmd_vel):

    ros2 run teleop_twist_keyboard teleop_twist_keyboard

The base controller (rover_base) is not started here; MM-7's sim.launch.py
includes this file and starts it. Without it there is no odom frame, so use
base_link as RViz's fixed frame.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.substitutions import (
    Command,
    LaunchConfiguration,
    PathJoinSubstitution,
    PythonExpression,
)
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    gazebo_share = FindPackageShare('rover_gazebo')
    description_share = FindPackageShare('rover_description')
    world = LaunchConfiguration('world')
    use_sim_time = ParameterValue(LaunchConfiguration('use_sim_time'), value_type=bool)

    # -r: run at start. -s --headless-rendering: server only, sensors rendered
    # without a display (the gpu_lidar publishes nothing otherwise).
    gz_args = PythonExpression(
        [
            "'-r ' + ('-s --headless-rendering ' if '",
            LaunchConfiguration('headless'),
            "' == 'true' else '') + '",
            world,
            "'",
        ]
    )

    robot_description = ParameterValue(
        Command(['xacro ', PathJoinSubstitution([description_share, 'urdf', 'rover.urdf.xacro'])]),
        value_type=str,
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                'world',
                default_value=PathJoinSubstitution([gazebo_share, 'worlds', 'rover_room.sdf']),
            ),
            DeclareLaunchArgument('headless', default_value='false'),
            DeclareLaunchArgument('use_sim_time', default_value='true'),
            DeclareLaunchArgument('x', default_value='0.0'),
            DeclareLaunchArgument('y', default_value='0.0'),
            DeclareLaunchArgument('yaw', default_value='0.0'),
            IncludeLaunchDescription(
                PathJoinSubstitution(
                    [FindPackageShare('ros_gz_sim'), 'launch', 'gz_sim.launch.py']
                ),
                launch_arguments={'gz_args': gz_args, 'on_exit_shutdown': 'true'}.items(),
            ),
            Node(
                package='robot_state_publisher',
                executable='robot_state_publisher',
                parameters=[
                    {'robot_description': robot_description, 'use_sim_time': use_sim_time}
                ],
            ),
            Node(
                package='ros_gz_sim',
                executable='create',
                arguments=[
                    '-topic',
                    'robot_description',
                    '-name',
                    'rover',
                    '-x',
                    LaunchConfiguration('x'),
                    '-y',
                    LaunchConfiguration('y'),
                    '-z',
                    '0.01',
                    '-Y',
                    LaunchConfiguration('yaw'),
                ],
            ),
            Node(
                package='ros_gz_bridge',
                executable='parameter_bridge',
                parameters=[
                    {
                        'config_file': PathJoinSubstitution(
                            [gazebo_share, 'config', 'gz_bridge.yaml']
                        ),
                        'use_sim_time': use_sim_time,
                    }
                ],
            ),
        ]
    )
