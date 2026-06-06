from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "publish_hz",
                default_value="50.0",
                description="ROS publish rate for joint state and torso IMU topics.",
            ),
            DeclareLaunchArgument(
                "sim_steps_per_tick",
                default_value="10",
                description="Number of MuJoCo physics steps per ROS timer tick.",
            ),
            DeclareLaunchArgument(
                "enable_viewer",
                default_value="false",
                description="Open a MuJoCo viewer window for the simulated humanoid.",
            ),
            Node(
                package="humanoid_lite_bridge",
                executable="humanoid_lite_bridge",
                name="humanoid_lite_bridge",
                output="screen",
                parameters=[
                    {
                        "publish_hz": LaunchConfiguration("publish_hz"),
                        "sim_steps_per_tick": LaunchConfiguration("sim_steps_per_tick"),
                        "enable_viewer": LaunchConfiguration("enable_viewer"),
                    }
                ],
            ),
        ]
    )
