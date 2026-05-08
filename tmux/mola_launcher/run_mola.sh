#!/usr/bin/env bash
# Usage: ./run_mola.sh [rosbag|reloc|live] [bag_path] [map_base_path]
#   rosbag: Offline mapping from rosbag
#     bag_path: Path to input rosbag file (default: /home/ros/mola_ws/labapt_bag/labapt_bag_0.mcap)
#     map_base_path: Base path for output maps (default: /home/ros/mola_ws/labapt)
#   reloc: Live relocalization from ROS2
#   live: Live mapping from ROS2

set -euo pipefail

MODE="${1:-reloc}"

# Source workspace environment if not already sourced
if [ -f "$(dirname "$0")/../../install/setup.bash" ]; then
  set +u
  source "$(dirname "$0")/../../install/setup.bash"
  set -u
fi

export MOLA_CONFIG_PREFIX=/home/ros/mola_ws/src/mola/config/mola
export MOLA_ODOMETRY_PIPELINE_YAML=$MOLA_CONFIG_PREFIX/lidar3d-gicp-indoor.yaml
export MOLA_DESKEW_METHOD=MotionCompensationMethod::IMU
export MOLA_LIDAR_TOPIC=/livox/lidar
export MOLA_IMU_TOPIC=/livox/imu

export MOLA_TF_BASE_LINK=livox_frame
export MOLA_LO_PUBLISH_VEHICLE_FRAME=$MOLA_TF_BASE_LINK
export MOLA_TF_FOOTPRINT_LINK=basenav_f/base_footprint
export MOLA_TF_FOOTPRINT_TO_BASE_LINK='[0, 0, 0, 0, 0, 0]'
export MOLA_TF_MAP=basenav_f/map
export MOLA_LO_PUBLISH_REF_FRAME=$MOLA_TF_MAP
export MOLA_TF_ESTIMATED_ODOMETRY=basenav_f/odom
export MOLA_ODOMETRY_TOPIC=/basenav_t/odom

# export MOLA_STATE_ESTIMATOR=mola::state_estimation_smoother::StateEstimationSmoother
# export MOLA_STATE_ESTIMATOR_YAML=$MOLA_CONFIG_PREFIX/state-estimation-smoother.yaml

# Using StateEstimationSimple (default) - robust to ICP failures
# export MOLA_STATE_ESTIMATOR=mola::state_estimation_smoother::StateEstimationSmoother
export MOLA_STATE_ESTIMATOR_YAML=$MOLA_CONFIG_PREFIX/state-estimation-simple.yaml
export MOLA_STATE_ESTIMATOR_PUBLISH_RATE=20.0

# StateEstimationSimple doesn't publish localization updates, so use lidar_odometry
export MOLA_LOCALIZATION_PUBLISH_TF_SOURCE=lidar_odometry
export MOLA_LOCALIZATION_PUBLISH_ODOM_MSGS_SOURCE=lidar_odometry
# export MOLA_NAVSTATE_ENFORCE_PLANAR_MOTION=true

export MOLA_FORWARD_ROS_TF_ODOM_TO_MOLA=true
export MOLA_RELOCALIZE_TOPIC=/mola_slam/initialpose

# export MOLA_IGNORE_NO_POINT_STAMPS=false
export MOLA_LOCAL_MAP_MAX_SIZE=0  # deletion of distant key-frames is disabled
export MOLA_LOCALIZ_USE_REP105=true # ??

# export MOLA_PROFILER=false
# export MOLA_VERBOSITY_BRIDGE_ROS2=INFO   # set to DEBUG for debugging; will cost CPU

# sane shared defaults (override per-mode only if needed)
export MOLA_CLOUD_DECIMATION_VOXEL_SIZE=0.10  # map voxel size
export MOLA_CLOUD_ICP_VOXEL_SIZE=0.10         # ICP voxel size
export MOLA_DECIMATED_POINTS_ICP=4000

# export MOLA_MINIMUM_ICP_QUALITY=0.60
# export MOLA_MAX_ICP_ITERATIONS=35
# export MOLA_ADAPT_THRESHOLD_ALPHA=0.995

case "$MODE" in
  rosbag)
    BAG_PATH="${2:-/home/ros/mola_ws/labapt_bag/labapt_bag_0.mcap}"
    MAP_BASE="${3:-/home/ros/mola_ws/labapt}"

    export MOLA_INPUT_ROSBAG2="$BAG_PATH"
    export MOLA_SAVE_MM="${MAP_BASE}.mm"
    export MOLA_SIMPLEMAP_OUTPUT="${MAP_BASE}.simplemap"
    export MOLA_SIMPLEMAP_GENERATE_LAZY_LOAD=true
    export MOLA_GENERATE_SIMPLEMAP=true
    export MOLA_TIME_WARP=0.5
    export MOLA_DATASET_EXECUTION_RATE=40

    export MOLA_CLOUD_DECIMATION_VOXEL_SIZE=0.08  # map voxel size (higher quality)
    export MOLA_CLOUD_ICP_VOXEL_SIZE=0.06         # ICP voxel size (finest for accuracy)
    export MOLA_DECIMATED_POINTS_ICP=6000
    
    # export MOLA_MAX_ICP_ITERATIONS=40

    CONFIG_FILE=$MOLA_CONFIG_PREFIX/lidar_odometry_from_rosbag2.yaml
    ;;
  reloc)
    export MOLA_WITH_GUI=true
    export MOLA_START_ACTIVE=false
    export MOLA_MAPPING_ENABLED=false
    export MOLA_GENERATE_SIMPLEMAP=false
    export MOLA_MINIMUM_ICP_QUALITY=0.50
    export MOLA_MAX_TIME_TO_USE_VELOCITY_MODEL=10.0  # Allow this much bad ICP time

    export MOLA_LO_PUBLISH_DESKEWED_SCANS=true # TODO: why do i need this? is dynamic_map.py actually even using it? if not, remove, its expensive

    CONFIG_FILE=$MOLA_CONFIG_PREFIX/lidar_odometry_ros2_reloc.yaml
    ;;
  live)
    export MOLA_WITH_GUI=true
    export MOLA_START_ACTIVE=true
    export MOLA_MAPPING_ENABLED=true
    export MOLA_GENERATE_SIMPLEMAP=true

    CONFIG_FILE=$MOLA_CONFIG_PREFIX/lidar_odometry_ros2_reloc.yaml
    ;;
  *)
    echo "Usage: ./run_mola.sh [rosbag|reloc|live] [bag_path] [map_base_path]"
    exit 1
    ;;
esac

exec mola-cli "$CONFIG_FILE"