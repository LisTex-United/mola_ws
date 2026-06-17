#!/bin/bash
# ros2_nav_deps.sh — Install dependencies needed for MOLA localization + Livox driver.
# Stripped down from full cobot_demo version; keeps only what's required to run:
#   - livox_ros_driver2
#   - mola-cli (reloc mode)
#   - ros2 service call /map_load mola_msgs/srv/MapLoad

set -e  # Exit on any error
set -x  # Print commands as they execute

ROS_DISTRO=humble

apt-get update

# =============================================================================
# Build toolchain (needed for colcon builds inside the container)
# =============================================================================
apt-get install -y --no-install-recommends \
  python3-pip \
  python-is-python3 \
  gcc \
  g++ \
  clang \
  ninja-build \
  gdb

# =============================================================================
# Core libraries required by MOLA / MRPT / Livox
# =============================================================================
apt-get install -y --no-install-recommends \
  libeigen3-dev \
  libgtest-dev \
  libtbb-dev \
  libgoogle-glog-dev \
  libgflags-dev \
  libsuitesparse-dev \
  libceres-dev \
  libblas-dev \
  liblapack-dev \
  libfreeimage3 \
  libfreeimage-dev \
  libncurses5-dev \
  netbase

# =============================================================================
# ROS 2 packages
# =============================================================================
apt-get install -y \
  ros-dev-tools \
  ros-$ROS_DISTRO-nav-msgs \
  ros-$ROS_DISTRO-gps-msgs \
  ros-$ROS_DISTRO-geographic-msgs \
  ros-$ROS_DISTRO-rviz2 \
  ros-$ROS_DISTRO-rosbag2-storage-mcap \
  ros-$ROS_DISTRO-diagnostic-updater \
  ros-$ROS_DISTRO-foxglove-bridge \
  ros-$ROS_DISTRO-nav2-map-server

# =============================================================================
# Python / colcon tools
# =============================================================================
apt-get install -y \
  python3-colcon-common-extensions \
  python3-colcon-clean \
  python3-rosdep \
  python3-vcstool

# =============================================================================
# General dev/ops tools
# =============================================================================
apt-get install -y \
  iputils-ping \
  net-tools \
  less \
  rsync \
  tree \
  unzip \
  htop

# =============================================================================
# Post-installation setup
# =============================================================================
# Copy eigen3 headers to standard location (needed by some MRPT CMake configs)
cp -r /usr/include/eigen3/* /usr/include/ 2>/dev/null || true

rosdep update --rosdistro $ROS_DISTRO 2>/dev/null || true
