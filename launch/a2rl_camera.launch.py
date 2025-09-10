from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.substitutions import LaunchConfiguration

def generate_launch_description():
    camera_info_url = LaunchConfiguration('camera_info_url')
    sensor_id = LaunchConfiguration('sensor_id')
    fps = LaunchConfiguration('fps')

    return LaunchDescription([
        DeclareLaunchArgument('camera_info_url', default_value=''),
        DeclareLaunchArgument('sensor_id', default_value='0'),
        DeclareLaunchArgument('fps', default_value='60'),
        ExecuteProcess(
            cmd=[
                'python3', 'camera_node.py',
                '--ros-args',
                '-p', ['camera_info_url:=', camera_info_url],
                '-p', ['sensor_id:=', sensor_id],
                '-p', ['fps:=', fps],
            ],
            cwd='.',
            output='screen',
        ),
    ])
