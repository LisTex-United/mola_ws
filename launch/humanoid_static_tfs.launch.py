#!/usr/bin/env python3
# NOTE: I have applied a Rx(180,0,0), but there is also a slight rotation along Z axis which is not considered here.
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    # Frames
    trunk_frame = LaunchConfiguration("trunk_frame")
    lidar_frame = LaunchConfiguration("lidar_frame")

    # Trunk -> LiDAR translation (meters)
    lidar_x = LaunchConfiguration("lidar_x")
    lidar_y = LaunchConfiguration("lidar_y")
    lidar_z = LaunchConfiguration("lidar_z")

    # Trunk -> LiDAR quaternion (qx qy qz qw)
    # RPY = (180°, 0°, 0°): sensor is installed upside-down on the chest.
    # RPY = (0, 0, 90): x-axis of sensor is 90 degree rotated.
    # Rx(180°): livox_X = Trunk_X (forward), livox_Y = -Trunk_Y (right), livox_Z = -Trunk_Z (down).
    # Result in livox_frame: floor at +Z, left wall at -Y — correct for downward-facing inverted sensor.
    lidar_qx = LaunchConfiguration("lidar_qx")
    lidar_qy = LaunchConfiguration("lidar_qy")
    lidar_qz = LaunchConfiguration("lidar_qz")
    lidar_qw = LaunchConfiguration("lidar_qw")

    return LaunchDescription(
        [
            DeclareLaunchArgument("trunk_frame", default_value="Trunk"),
            DeclareLaunchArgument("lidar_frame", default_value="livox_frame"),
            DeclareLaunchArgument("lidar_x", default_value="0.095"),
            DeclareLaunchArgument("lidar_y", default_value="0.0"),
            DeclareLaunchArgument("lidar_z", default_value="0.04"),
            DeclareLaunchArgument("lidar_qx", default_value="0.707"), #1/sqrt(2)
            DeclareLaunchArgument("lidar_qy", default_value="0.707"), #TODO Check this
            DeclareLaunchArgument("lidar_qz", default_value="0.0"),
            DeclareLaunchArgument("lidar_qw", default_value="0.0"),
            # Trunk -> livox_frame
            Node(
                package="tf2_ros",
                executable="static_transform_publisher",
                name="static_tf_trunk_to_lidar",
                arguments=[
                    lidar_x,
                    lidar_y,
                    lidar_z,
                    lidar_qx,
                    lidar_qy,
                    lidar_qz,
                    lidar_qw,
                    trunk_frame,
                    lidar_frame,
                ],
                output="screen",
            ),
            # livox_frame -> livox_imu_frame
            Node(
                package="tf2_ros",
                executable="static_transform_publisher",
                name="static_tf_lidar_to_imu",
                arguments=[
                    "0.011",
                    "0.0234",
                    "-0.044",
                    "-0.00258",
                    "0.01268",
                    "0.00668",
                    lidar_frame,
                    "livox_imu_frame",
                ],
                output="screen",
            ),
        ]
    )
