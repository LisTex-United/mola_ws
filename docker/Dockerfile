ARG BASE_IMAGE=nvcr.io/nvidia/l4t-jetpack:r36.4.0
FROM ${BASE_IMAGE}
ARG TARGETARCH

ENV DEBIAN_FRONTEND=noninteractive
ARG ros_distro=humble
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
# ROS 2 Humble
# =============================================================================
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y software-properties-common curl && \
    add-apt-repository universe && \
    curl -sSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key -o /usr/share/keyrings/ros-archive-keyring.gpg && \
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros2/ubuntu $(. /etc/os-release && echo $UBUNTU_CODENAME) main" | tee /etc/apt/sources.list.d/ros2.list > /dev/null && \
    apt-get update && apt-get install -y --no-install-recommends \
    ros-humble-desktop \
    ros-dev-tools

# Initialize rosdep
RUN rosdep init
RUN --mount=type=cache,target=/root/.ros/rosdep \
    rosdep update

COPY scripts/ros2_nav_deps.sh /tmp/ros2_nav_deps.sh
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    /tmp/ros2_nav_deps.sh && rm /tmp/ros2_nav_deps.sh

# OpenGL / display libraries are already included in l4t-jetpack
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y \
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
    libfreeglut3-dev \
    xorg-dev \
    libcli11-dev \
    tmux

# =============================================================================
# WebViz (web-based robot visualization) dependencies
# qtbase5-dev, libqt5websockets5-dev, liblua5.1-0-dev, libgoogle-glog-dev,
# libgflags-dev, libgtest-dev
# =============================================================================
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y \
    qtbase5-dev \
    libqt5websockets5-dev \
    liblua5.1-0-dev \
    libgoogle-glog-dev \
    libgflags-dev \
    libgtest-dev

# =============================================================================
# Livox SDK2 (required by livox_ros_driver2)
# Externally tracked — DO NOT chain commands with && in .sh -> silent failures
# =============================================================================
COPY patches/livox-noble.patch /tmp/livox-patch.patch
COPY scripts/install_livox_lidar.sh /tmp/install_livox_lidar.sh
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    /tmp/install_livox_lidar.sh && rm /tmp/install_livox_lidar.sh

# =============================================================================
# GTSAM (required by mola_state_estimation_smoother)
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

# =============================================================================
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
    echo "export CMAKE_ARGS='-Wno-dev'" >> /home/${USERNAME}/.bash_profile && \
    echo "alias vncstart='vnc start'" >> /home/${USERNAME}/.bash_profile && \
    echo "alias vncstop='vnc stop'" >> /home/${USERNAME}/.bash_profile && \
    echo "export VGL_DISPLAY=/dev/dri/card0" >> /home/${USERNAME}/.bash_profile

# =============================================================================
# Switch to User Context
# =============================================================================
USER $username
ENV HOME=/home/$username
WORKDIR /home/$username

RUN mkdir -p /home/${USERNAME}/.cache
RUN sudo chmod -R 777 /home/${USERNAME}/.cache

# Disable XFCE screen locking (VNC already has its own password auth)
RUN mkdir -p /home/${USERNAME}/.config/xfce4/xfconf/xfce-perchannel-xml && \
    printf '%s\n' \
    '<?xml version="1.0" encoding="UTF-8"?>' \
    '<channel name="xfce4-screensaver" version="1.0">' \
    '  <property name="lock" type="bool" value="false"/>' \
    '  <property name="saver" type="bool" value="false"/>' \
    '  <property name="enabled" type="bool" value="false"/>' \
    '</channel>' \
    > /home/${USERNAME}/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-screensaver.xml && \
    chown -R ${UID}:${GID} /home/${USERNAME}/.config

# =============================================================================
# TurboVNC + VirtualGL (remote GUI access)
# =============================================================================
USER root

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y \
    xfce4 \
    xfce4-goodies \
    dbus-x11 \
    libxtst6 \
    libglu1-mesa \
    libegl1 \
    libglx-mesa0 \
    && rm -rf /var/lib/apt/lists/*

# Install VirtualGL
RUN wget -q https://github.com/VirtualGL/virtualgl/releases/download/3.1.2/virtualgl_3.1.2_${TARGETARCH}.deb -O /tmp/virtualgl.deb && \
    apt-get install -y /tmp/virtualgl.deb && \
    rm /tmp/virtualgl.deb

# Install TurboVNC
RUN wget -q https://github.com/TurboVNC/turbovnc/releases/download/3.2.1/turbovnc_3.2.1_${TARGETARCH}.deb -O /tmp/turbovnc.deb && \
    apt-get install -y /tmp/turbovnc.deb && \
    rm /tmp/turbovnc.deb && \
    ln -sf /opt/TurboVNC/bin/* /usr/local/bin/

# Add user to vglusers group for VirtualGL GPU access
RUN groupadd -f vglusers && usermod -aG vglusers ${USERNAME}

# Copy VNC startup script
COPY scripts/vnc /usr/local/bin/vnc
RUN chmod a+rx /usr/local/bin/vnc

# Switch back to user
USER $username

# =============================================================================
# System Updates and Cleanup
# =============================================================================
RUN echo "cd /home/${USERNAME}/mola_ws" | sudo tee -a /home/${USERNAME}/.bash_profile
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    sudo apt-get update && sudo apt-get upgrade -y && sudo apt-get autoremove -y && sudo apt-get autoclean -y && sudo apt-get clean -y
