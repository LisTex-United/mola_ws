#!/bin/bash
# checkout.sh — Clone/update all source packages in src/
# Run this from the repo root before the first build, or to pull updates.
set -e

ROOT="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." && pwd )"
SRC="$ROOT/src"

clone_or_update() {
    local url="$1"
    local dest="$2"
    local tag="${3:-}"

    if [ -d "$dest/.git" ]; then
        echo "[update] $dest"
        git -C "$dest" fetch --tags --quiet
        if [ -n "$tag" ]; then
            git -C "$dest" checkout "$tag" --quiet
        else
            git -C "$dest" pull --quiet
        fi
    else
        echo "[clone]  $dest"
        if [ -n "$tag" ]; then
            # Try shallow clone with --branch (works for tags/branches)
            if git clone --depth=1 --branch "$tag" "$url" "$dest" 2>/dev/null; then
                :
            else
                # Fallback to full clone and checkout (required for SHAs)
                git clone "$url" "$dest" --quiet
                git -C "$dest" checkout "$tag" --quiet
            fi
        else
            git clone --depth=1 "$url" "$dest" --quiet
        fi
    fi
}

# ---------------------------------------------------------------------------
# Repositories
# ---------------------------------------------------------------------------

# livox_ros_driver2
clone_or_update \
    "git@github.com:LisTex-United/livox_ros_driver2.git" \
    "$SRC/livox_ros_driver2" \
    "master"

# marker_msgs
clone_or_update \
    "git@github.com:LisTex-United/marker_msgs.git" \
    "$SRC/marker_msgs" \
    "ros2"

# mola
clone_or_update \
    "git@github.com:LisTex-United/mola.git" \
    "$SRC/mola" \
    "mola-2.9.0"

# mola_common
clone_or_update \
    "git@github.com:LisTex-United/mola_common.git" \
    "$SRC/mola_common" \
    "mola-common-0.6.1"

# mola_imu_preintegration
clone_or_update \
    "git@github.com:LisTex-United/mola_imu_preintegration.git" \
    "$SRC/mola_imu_preintegration" \
    "mola-imu-1.16.1"

# mola_lidar_odometry
clone_or_update \
    "git@github.com:LisTex-United/mola_lidar_odometry.git" \
    "$SRC/mola_lidar_odometry" \
    "mola-lidar-odom-2.2.1"

# mola_sm_loop_closure
clone_or_update \
    "git@github.com:LisTex-United/mola_sm_loop_closure.git" \
    "$SRC/mola_sm_loop_closure" \
    "21f2ac16452f419a1a0ff5a90fded8877a10df85"

# mola_state_estimation
clone_or_update \
    "git@github.com:LisTex-United/mola_state_estimation.git" \
    "$SRC/mola_state_estimation" \
    "mola-state-est-2.4.2"

# mp2p_icp
clone_or_update \
    "git@github.com:LisTex-United/mp2p_icp.git" \
    "$SRC/mp2p_icp" \
    "mp2p-icp-2.10.3"

# mrpt_msgs
clone_or_update \
    "git@github.com:LisTex-United/mrpt_msgs.git" \
    "$SRC/mrpt_msgs" \
    "main"

# mrpt_navigation
clone_or_update \
    "git@github.com:LisTex-United/mrpt_navigation.git" \
    "$SRC/mrpt_navigation" \
    "mrpt-navigation-2.5.0"

# mrpt_path_planning
clone_or_update \
    "git@github.com:LisTex-United/mrpt_path_planning.git" \
    "$SRC/mrpt_path_planning" \
    "mrpt-path-planning-1.0.0"

# mrpt_ros
clone_or_update \
    "git@github.com:LisTex-United/mrpt_ros.git" \
    "$SRC/mrpt_ros" \
    "mrpt-ros-2.15.18"

# mrpt_ros_bridge
clone_or_update \
    "git@github.com:LisTex-United/mrpt_ros_bridge.git" \
    "$SRC/mrpt_ros_bridge" \
    "mrpt-ros-bridge-3.5.3"

# pose_cov_ops
clone_or_update \
    "git@github.com:LisTex-United/pose_cov_ops.git" \
    "$SRC/pose_cov_ops" \
    "main"

echo ""
echo "Checkout complete."
