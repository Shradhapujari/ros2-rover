"""Show the rover model: robot_state_publisher, joint_state_publisher and RViz.

    ros2 launch rover_description display.launch.py
    ros2 launch rover_description display.launch.py rviz:=false

joint_state_publisher holds the wheel joints at zero so the TF tree is
complete without the base controller. Leave it off (jsp:=false) once the base
controller publishes /joint_states.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import Command, LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    share = FindPackageShare('rover_description')
    use_sim_time = LaunchConfiguration('use_sim_time')

    robot_description = ParameterValue(
        Command(['xacro ', PathJoinSubstitution([share, 'urdf', 'rover.urdf.xacro'])]),
        value_type=str,
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument('use_sim_time', default_value='false'),
            DeclareLaunchArgument('rviz', default_value='true'),
            DeclareLaunchArgument('jsp', default_value='true'),
            Node(
                package='robot_state_publisher',
                executable='robot_state_publisher',
                parameters=[
                    {'robot_description': robot_description, 'use_sim_time': use_sim_time}
                ],
            ),
            Node(
                package='joint_state_publisher',
                executable='joint_state_publisher',
                parameters=[{'use_sim_time': use_sim_time}],
                condition=IfCondition(LaunchConfiguration('jsp')),
            ),
            Node(
                package='rviz2',
                executable='rviz2',
                arguments=['-d', PathJoinSubstitution([share, 'rviz', 'display.rviz'])],
                parameters=[{'use_sim_time': use_sim_time}],
                condition=IfCondition(LaunchConfiguration('rviz')),
            ),
        ]
    )
