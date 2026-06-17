#!/usr/bin/env bash
# Usage: ./run_mola.sh [rosbag|reloc|live] [bag_path] [map_base_path]
#   rosbag: Offline mapping from rosbag
#     bag_path: Path to input rosbag file (default: /home/ros/mola_ws/labapt_bag/labapt_bag_0.mcap)
#     map_base_path: Base path for output maps (default: /home/ros/mola_ws/labapt)
#   reloc: Live relocalization from ROS2
#   live: Live mapping from ROS2

set -euo pipefail

MODE="${1:-reloc}"

# Source workspace environment if not already sourced:
# `scripts/` lives at `<ws_root>/scripts`, so `install/` is `<ws_root>/install`.
WS_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ -f "${WS_ROOT}/install/setup.bash" ]; then
  set +u
  source "${WS_ROOT}/install/setup.bash"
  set -u
fi

export MOLA_CONFIG_PREFIX=/home/booster/mola_ws/params
export MOLA_ODOMETRY_PIPELINE_YAML=$MOLA_CONFIG_PREFIX/lidar3d-gicp-indoor.yaml
# export MOLA_ODOMETRY_PIPELINE_YAML=/home/booster/Workspace/mola_ws/src/mola_lidar_odometry/pipelines/lidar3d-default.yaml
export MOLA_NAVSTATE_IMU_SENSOR_NAME='$^' # keep IMU out of state estimator until the Livox extrinsic is validated
export MOLA_DESKEW_METHOD=MotionCompensationMethod::None # lidar-only mapping baseline; current IMU deskew is unstable
export MOLA_OPTIMIZE_TWIST=false # keep disabled for map-quality runs
export MOLA_LIDAR_TOPIC=/livox/lidar
# export MOLA_IMU_TOPIC=/livox/imu_corrected
export MOLA_IMU_TOPIC=/livox/imu

export MOLA_TF_BASE_LINK=Trunk
export MOLA_LO_PUBLISH_VEHICLE_FRAME=$MOLA_TF_BASE_LINK
# Disable MOLA publishing a static base_footprint->base_link TF.
# Use an explicit YAML empty string literal to avoid MRPT YAML parse errors from an empty scalar.
export MOLA_TF_FOOTPRINT_LINK="''"
export MOLA_TF_FOOTPRINT_TO_BASE_LINK='[0, 0, 0, 0, 0, 0]'
export MOLA_TF_MAP=map
export MOLA_LO_PUBLISH_REF_FRAME=$MOLA_TF_MAP
unset MOLA_TF_ESTIMATED_ODOMETRY
unset MOLA_ODOMETRY_TOPIC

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

export MOLA_FORWARD_ROS_TF_ODOM_TO_MOLA=false
export MOLA_RELOCALIZE_TOPIC=/mola_slam/initialpose

# export MOLA_IGNORE_NO_POINT_STAMPS=false
export MOLA_LOCAL_MAP_MAX_SIZE=30  # deletion of distant key-frames is disabled
export MOLA_LOCALIZ_USE_REP105=false

# export MOLA_PROFILER=false
# export MOLA_VERBOSITY_BRIDGE_ROS2=INFO   # set to DEBUG for debugging; will cost CPU
# export MOLA_VERBOSITY_MOLA_LO=DEBUG
# export MOLA_VERBOSITY_MOLA_STATE_ESTIMATOR=DEBUG

# sane shared defaults (override per-mode only if needed)
export MOLA_CLOUD_DECIMATION_VOXEL_SIZE=0.10  # map voxel size
export MOLA_CLOUD_ICP_VOXEL_SIZE=0.10         # ICP voxel size
export MOLA_DECIMATED_POINTS_ICP=4000
export MOLA_SCAN_POINT_STAMPS_ADJUST_METHOD=TimestampAdjustMethod::MiddleIsZero

# export MOLA_MINIMUM_ICP_QUALITY=0.60
# export MOLA_MAX_ICP_ITERATIONS=35
# export MOLA_ADAPT_THRESHOLD_ALPHA=0.995

case "$MODE" in
  rosbag)
    BAG_PATH="${2:-/home/ros/mola_ws/labapt_bag/labapt_bag_0.mcap}"
    MAP_BASE="${3:-/home/ros/mola_ws/labapt}"

    export MOLA_WITH_GUI=${MOLA_WITH_GUI:-true}
    export MOLA_INPUT_ROSBAG2="$BAG_PATH"
    export MOLA_SAVE_MM="${MAP_BASE}.mm"
    export MOLA_SIMPLEMAP_OUTPUT="${MAP_BASE}.simplemap"
    export MOLA_SAVE_TRAJECTORY=true
    export MOLA_TUM_TRAJECTORY_OUTPUT="${MAP_BASE}_trajectory.tum"
    export MOLA_GUI_CLOUDS_DECAY_SECS=3600  # keep clouds visible after bag ends
    export MOLA_SIMPLEMAP_GENERATE_LAZY_LOAD=true # If true, a separate directory will be created alongside the .simplemap and pointclouds will be externally serialized there.
    export MOLA_GENERATE_SIMPLEMAP=true
    export MOLA_TIME_WARP=0.15 # Slow down playback to prevent dropped frames!
    export MOLA_DATASET_EXECUTION_RATE=40
    # Use corrected per-point timestamps with linear twist deskew; keep IMU out for now.
    export MOLA_IMU_TOPIC=/__mola_disabled_imu
    export MOLA_DESKEW_METHOD=MotionCompensationMethod::Linear
    export MOLA_OPTIMIZE_TWIST=true
    export MOLA_MINIMUM_ICP_QUALITY=0.75

    # Override the bag TF for offline mapping with the same lidar pose recorded
    # in tf_static, but make it available before the first lidar packets.
    export MOLA_USE_FIXED_LIDAR_POSE=true
    export LIDAR_POSE_X=0.095
    export LIDAR_POSE_Y=0
    export LIDAR_POSE_Z=0.04
    export LIDAR_POSE_YAW=90
    export LIDAR_POSE_PITCH=0
    export LIDAR_POSE_ROLL=180

    # Keep map/simplemap insertion thresholds deterministic for offline mapping.
    # The YAML defaults scale with estimated angular velocity; once ICP starts to
    # slip during turns, that feedback can suppress keyframes and make recovery worse.
    export MOLA_MIN_XYZ_BETWEEN_MAP_UPDATES=0.25
    export MOLA_MIN_ROT_BETWEEN_MAP_UPDATES=8
    export MOLA_SIMPLEMAP_MIN_XYZ=0.35
    export MOLA_SIMPLEMAP_MIN_ROT=10

    # export MOLA_CLOUD_DECIMATION_VOXEL_SIZE=0.08  # map voxel size (higher quality)
    # export MOLA_CLOUD_ICP_VOXEL_SIZE=0.06         # ICP voxel size (finest for accuracy)
    # export MOLA_DECIMATED_POINTS_ICP=6000
    
    # export MOLA_MAX_ICP_ITERATIONS=40

    CONFIG_FILE=$MOLA_CONFIG_PREFIX/lidar_odometry_from_rosbag2.yaml
    ;;
  reloc)
    export MOLA_WITH_GUI=${MOLA_WITH_GUI:-true}
    export MOLA_START_ACTIVE=false
    export MOLA_MAPPING_ENABLED=false
    export MOLA_GENERATE_SIMPLEMAP=false
    export MOLA_MINIMUM_ICP_QUALITY=0.50
    export MOLA_MAX_TIME_TO_USE_VELOCITY_MODEL=1.0  # Ban velocity model entirely to prevent flyaways!

    export MOLA_LO_PUBLISH_DESKEWED_SCANS=true # TODO: why do i need this? is dynamic_map.py actually even using it? if not, remove, its expensive

    CONFIG_FILE=$MOLA_CONFIG_PREFIX/lidar_odometry_ros2_reloc.yaml
    ;;
  live)
    export MOLA_WITH_GUI=false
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

MOLA_CLI_BIN="$(command -v mola-cli || true)"
if [ -z "${MOLA_CLI_BIN}" ]; then
  # Common layout after `colcon build --symlink-install`:
  if [ -x "${WS_ROOT}/install/mola_launcher/bin/mola-cli" ]; then
    MOLA_CLI_BIN="${WS_ROOT}/install/mola_launcher/bin/mola-cli"
  fi
fi

if [ -z "${MOLA_CLI_BIN}" ]; then
  echo "Error: 'mola-cli' not found in PATH." >&2
  echo "Hint: build the workspace inside the container, e.g.:" >&2
  echo "  cd ${WS_ROOT} && colcon build --symlink-install" >&2
  exit 127
fi

exec "${MOLA_CLI_BIN}" "$CONFIG_FILE"
