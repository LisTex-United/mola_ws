ARG BASE_IMAGE=nvcr.io/nvidia/cuda:13.0.0-devel-ubuntu24.04
FROM ${BASE_IMAGE}

ENV DEBIAN_FRONTEND=noninteractive
ARG ros_distro=jazzy
ARG gid
ARG uid
ARG username

# Setup Locale
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y locales \
    && locale-gen en_US.UTF-8
ENV LANG=en_US.UTF-8
ENV LANGUAGE=en_US:en
ENV LC_ALL=en_US.UTF-8

# Install base dependencies
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y \
    build-essential \
    cmake \
    git \
    vim \
    nano \
    wget \
    curl \
    gnupg2 \
    lsb-release \
    software-properties-common

# =============================================================================
# ROS 2 Jazzy
# =============================================================================
RUN set -eux; \
    ROS_APT_VER="$(curl -s https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest \
    | grep -F tag_name | awk -F\" '{print $4}')"; \
    curl -L -o /tmp/ros2-apt-source.deb \
    "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ROS_APT_VER}/ros2-apt-source_${ROS_APT_VER}.$(. /etc/os-release && echo ${UBUNTU_CODENAME:-noble})_all.deb"; \
    dpkg -i /tmp/ros2-apt-source.deb; rm /tmp/ros2-apt-source.deb

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends \
    ros-jazzy-desktop \
    ros-dev-tools

# Initialize rosdep
RUN rosdep init
RUN --mount=type=cache,target=/root/.ros/rosdep \
    rosdep update

COPY scripts/ros2_nav_deps.sh /tmp/ros2_nav_deps.sh
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    /tmp/ros2_nav_deps.sh && rm /tmp/ros2_nav_deps.sh

# =============================================================================
# OpenGL / display libraries (needed for MOLA/MRPT 3D GUI)
# =============================================================================
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y \
    libegl1 \
    libgles2 \
    libglvnd-dev \
    libgl1-mesa-dev \
    libgl1-mesa-dri \
    mesa-utils

# =============================================================================
# Fix for fastrtps shared-memory errors + MRPT/MOLA GUI deps
# =============================================================================
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y \
    fastdds-tools \
    lsof \
    libglfw3-dev \
    xorg-dev \
    libcli11-dev \
    tmux

# =============================================================================
# Livox SDK2 (required by livox_ros_driver2)
# Externally tracked — DO NOT chain commands with && in .sh -> silent failures
# =============================================================================
COPY patches/livox-noble.patch /tmp/livox-noble.patch
COPY scripts/install_livox_lidar.sh /tmp/install_livox_lidar.sh
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    /tmp/install_livox_lidar.sh && rm /tmp/install_livox_lidar.sh

# =============================================================================
# GTSAM (required by mola_state_estimation_smoother)
# No apt package for Ubuntu 24.04 noble — build from source
# =============================================================================
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y libtbb-dev libeigen3-dev
RUN --mount=type=cache,target=/root/.cache/gtsam,sharing=locked \
    git clone --depth=1 --branch 4.2.0 https://github.com/borglab/gtsam.git /tmp/gtsam && \
    cmake -S /tmp/gtsam -B /tmp/gtsam/build \
      -DCMAKE_BUILD_TYPE=Release \
      -DGTSAM_BUILD_TESTS=OFF \
      -DGTSAM_BUILD_EXAMPLES_ALWAYS=OFF \
      -DGTSAM_BUILD_UNSTABLE=ON \
      -DGTSAM_USE_SYSTEM_EIGEN=ON \
      -DGTSAM_WITH_TBB=OFF && \
    cmake --build /tmp/gtsam/build -j$(nproc) && \
    cmake --install /tmp/gtsam/build && \
    rm -rf /tmp/gtsam

# Container identity
ENV CONTAINER_NAME=mola

# =============================================================================
# User Creation and Configuration
# =============================================================================
ENV UID=$uid
ENV GID=$gid
ENV USERNAME=$username
ENV ROS_DISTRO=$ros_distro

# Create user and group, then configure sudo
RUN set -e && \
    getent group ${GID} || groupadd -g ${GID} ${USERNAME} && \
    if id ${UID} >/dev/null 2>&1; then \
    existing_user=$(id -nu ${UID}) && \
    usermod -l ${USERNAME} -d /home/${USERNAME} -m $existing_user 2>/dev/null || true && \
    usermod -g ${GID} ${USERNAME} 2>/dev/null || true; \
    else \
    useradd -u ${UID} -g ${GID} -m -s /bin/bash ${USERNAME}; \
    fi && \
    mkdir -p /home/${USERNAME} && \
    chown -R ${UID}:${GID} /home/${USERNAME} && \
    usermod -aG sudo ${USERNAME} && \
    echo "${USERNAME} ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/${USERNAME} && \
    chmod 0440 /etc/sudoers.d/${USERNAME} && \
    visudo -c && \
    usermod -aG video ${USERNAME}

RUN echo "export PATH=/home/${USERNAME}/.local/bin/:${PATH}" >> /home/${USERNAME}/.bash_profile && \
    echo "export LC_ALL=C.UTF-8" >> /home/${USERNAME}/.bash_profile && \
    echo "export LANG=C.UTF-8" >> /home/${USERNAME}/.bash_profile && \
    echo "alias killros2='killall -9 ros2 _ros2_daemon rviz2 mola-cli'" >> /home/${USERNAME}/.bash_profile && \
    echo "source \"/opt/ros/${ROS_DISTRO}/setup.bash\" --" >> /home/${USERNAME}/.bash_profile && \
    echo "source \"/home/${USERNAME}/mola_ws/install/setup.bash\" --" >> /home/${USERNAME}/.bash_profile && \
    echo "export ROS_VERSION=2" >> /home/${USERNAME}/.bash_profile && \
    echo "export FASTDDS_BUILTIN_TRANSPORTS=UDPv4" >> /home/${USERNAME}/.bash_profile && \
    echo "export PS1='\[\e[0;32m\][mola]:\u@\h:\w\$ \[\e[0m\]'" >> /home/${USERNAME}/.bash_profile && \
    echo "export LD_LIBRARY_PATH=/usr/lib/aarch64-linux-gnu:/lib/aarch64-linux-gnu:\$LD_LIBRARY_PATH" >> /home/${USERNAME}/.bash_profile && \
    echo "export CMAKE_ARGS='-Wno-dev'" >> /home/${USERNAME}/.bash_profile

# =============================================================================
# Switch to User Context
# =============================================================================
USER $username
ENV HOME=/home/$username
WORKDIR /home/$username

RUN mkdir -p /home/ros/.cache
RUN sudo chmod -R 777 /home/ros/.cache

# =============================================================================
# System Updates and Cleanup
# =============================================================================
RUN echo "cd /home/${USERNAME}/mola_ws" | sudo tee -a /home/${USERNAME}/.bash_profile
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    sudo apt-get update && sudo apt-get upgrade -y && sudo apt-get autoremove -y && sudo apt-get autoclean -y && sudo apt-get clean -y
