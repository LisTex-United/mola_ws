#!/bin/bash
ros2 service call /map_load mola_msgs/srv/MapLoad "map_path: '/home/ros/mola_ws/labapt'"
