"""slam_toolbox in online async mapping mode, with this package's parameters.

    ros2 launch rover_navigation slam.launch.py use_sim_time:=true

slam_toolbox is a lifecycle node: started as a plain Node it stays
unconfigured and does nothing (docs/decisions.md, pitfalls). So this includes
slam_toolbox's own online_async_launch.py, which configures and activates it.

Needs /scan, and the odom->base_link TF from the base controller. Save a map
with:

    ros2 run nav2_map_server map_saver_cli -f src/rover_navigation/maps/<name>
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    default_params = PathJoinSubstitution(
        [FindPackageShare('rover_navigation'), 'config', 'slam_toolbox.yaml']
    )
    online_async = PathJoinSubstitution(
        [FindPackageShare('slam_toolbox'), 'launch', 'online_async_launch.py']
    )
    return LaunchDescription(
        [
            DeclareLaunchArgument('use_sim_time', default_value='false'),
            DeclareLaunchArgument('slam_params_file', default_value=default_params),
            IncludeLaunchDescription(
                online_async,
                launch_arguments={
                    'use_sim_time': LaunchConfiguration('use_sim_time'),
                    'slam_params_file': LaunchConfiguration('slam_params_file'),
                    'autostart': 'true',
                    'use_lifecycle_manager': 'false',
                }.items(),
            ),
        ]
    )
