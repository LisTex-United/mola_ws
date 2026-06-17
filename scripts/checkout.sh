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
    "git@github.com:LisTexUnited/livox_ros_driver2.git" \
    "$SRC/livox_ros_driver2" \
    "master"

# marker_msgs
clone_or_update \
    "git@github.com:LisTexUnited/marker_msgs.git" \
    "$SRC/marker_msgs" \
    "ros2"

# mola
clone_or_update \
    "git@github.com:LisTexUnited/mola.git" \
    "$SRC/mola" \
    "2.2.1"

# mola_common
clone_or_update \
    "git@github.com:LisTexUnited/mola_common.git" \
    "$SRC/mola_common" \
    "0.5.2"

# mola_imu_preintegration
clone_or_update \
    "git@github.com:LisTexUnited/mola_imu_preintegration.git" \
    "$SRC/mola_imu_preintegration" \
    "1.14.0"

# mola_lidar_odometry
clone_or_update \
    "git@github.com:LisTexUnited/mola_lidar_odometry.git" \
    "$SRC/mola_lidar_odometry" \
    "c386f5a74763be45c0a52e085d6801c1d0d89f27"

# mola_sm_loop_closure
clone_or_update \
    "git@github.com:LisTexUnited/mola_sm_loop_closure.git" \
    "$SRC/mola_sm_loop_closure" \
    "21f2ac16452f419a1a0ff5a90fded8877a10df85"

# mola_state_estimation
clone_or_update \
    "git@github.com:LisTexUnited/mola_state_estimation.git" \
    "$SRC/mola_state_estimation" \
    "1.11.1"

# mp2p_icp
clone_or_update \
    "git@github.com:LisTexUnited/mp2p_icp.git" \
    "$SRC/mp2p_icp" \
    "b36e4e353ea9a64199d00d26f743e1014cd7ed97"

# mrpt_msgs
clone_or_update \
    "git@github.com:LisTexUnited/mrpt_msgs.git" \
    "$SRC/mrpt_msgs" \
    "0.6.0"

# mrpt_navigation
clone_or_update \
    "git@github.com:LisTexUnited/mrpt_navigation.git" \
    "$SRC/mrpt_navigation" \
    "2.3.0"

# mrpt_path_planning
clone_or_update \
    "git@github.com:LisTexUnited/mrpt_path_planning.git" \
    "$SRC/mrpt_path_planning" \
    "0.3.0"

# mrpt_ros
clone_or_update \
    "git@github.com:LisTexUnited/mrpt_ros.git" \
    "$SRC/mrpt_ros" \
    "2.15.1"

# mrpt_ros_bridge
clone_or_update \
    "git@github.com:LisTexUnited/mrpt_ros_bridge.git" \
    "$SRC/mrpt_ros_bridge" \
    "3.0.2"

# pose_cov_ops
clone_or_update \
    "git@github.com:LisTexUnited/pose_cov_ops.git" \
    "$SRC/pose_cov_ops" \
    "0.4.0"

echo ""
echo "Checkout complete."
