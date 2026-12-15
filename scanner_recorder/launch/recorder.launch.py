import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

def generate_launch_description():
    # 1. Locate the installed package share directory path
    pkg_share = get_package_share_directory('scanner_recorder')
    default_config_path = os.path.join(pkg_share, 'config', 'params.yaml')

    # 2. Declare dynamic runtime arguments (overridable via CLI)
    operator_arg = DeclareLaunchArgument(
        'operator', 
        default_value='unknown', 
        description='Name of the scanner operator'
    )
    mission_id_arg = DeclareLaunchArgument(
        'mission_id', 
        default_value='unassigned', 
        description='Current mission/field ID'
    )
    notes_arg = DeclareLaunchArgument(
        'notes', 
        default_value='', 
        description='Free-text field notes for this session'
    )

    # 3. Define the Recorder Node execution details
    recorder_node = Node(
        package='scanner_recorder',
        executable='recorder_node',
        name='scanner_recorder',
        output='screen',
        # Layer parameters: YAML files load first, CLI overrides load second
        parameters=[
            default_config_path, 
            {
                'operator': LaunchConfiguration('operator'),
                'mission_id': LaunchConfiguration('mission_id'),
                'notes': LaunchConfiguration('notes'),
            }
        ]
    )

    return LaunchDescription([
        operator_arg,
        mission_id_arg,
        notes_arg,
        recorder_node
    ])
