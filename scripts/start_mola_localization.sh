#!/usr/bin/env bash
set -euo pipefail

unset RMW_IMPLEMENTATION
unset CYCLONEDDS_URI
unset ROS_DOMAIN_ID
export ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET
export ROS_LOCALHOST_ONLY=0
ros2 daemon stop >/dev/null 2>&1 || true

MAP_BASENAME="${MAP_BASENAME:-/home/ros/cobot_demo/apt}"
PIPELINE="${PIPELINE:-$(ros2 pkg prefix mola_lidar_odometry)/share/mola_lidar_odometry/pipelines/lidar3d-icp.yaml}"

exec ros2 launch mola_lidar_odometry ros2-lidar-odometry.launch.py \
  start_active:=True \
  start_mapping_enabled:=False \
  lidar_topic_name:=/livox/lidar \
  ignore_lidar_pose_from_tf:=True \
  publish_localization_following_rep105:=False \
  mola_tf_base_link:=base_link \
  mola_lo_reference_frame:=map \
  mola_state_estimator_reference_frame:=map \
  mola_initial_map_mm_file:="${MAP_BASENAME}.mm" \
  mola_initial_map_sm_file:="${MAP_BASENAME}.simplemap" \
  mola_lo_pipeline:="$PIPELINE"