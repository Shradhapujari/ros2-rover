"""Start the base controller.

    ros2 launch rover_base base_controller.launch.py use_sim_time:=true

geometry_file defaults to rover_description's config/rover_geometry.yaml.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    return LaunchDescription(
        [
            DeclareLaunchArgument('use_sim_time', default_value='false'),
            DeclareLaunchArgument('geometry_file', default_value=''),
            Node(
                package='rover_base',
                executable='base_controller',
                parameters=[
                    {
                        'use_sim_time': ParameterValue(
                            LaunchConfiguration('use_sim_time'), value_type=bool
                        ),
                        'geometry_file': LaunchConfiguration('geometry_file'),
                    }
                ],
            ),
        ]
    )
