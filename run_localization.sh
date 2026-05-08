#!/bin/bash
ros2 service call /mola_runtime_param_set mola_msgs/srv/MolaRuntimeParamSet "{parameters: \"mola::LidarOdometry:lidar_odom:\n  active: true\n\"}"
