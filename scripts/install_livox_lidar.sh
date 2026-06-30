#!/bin/bash

set -e  # Exit on any error
set -x  # Print commands as they execute

BUILD_JOBS="${BUILD_JOBS:-2}"

# Check for sudo
if [ "$EUID" -ne 0 ]; then
  echo "Please run as root"
  exit
fi

# CMake is already installed in the base image

# Clone the SDK2 repository
git clone https://github.com/Livox-SDK/Livox-SDK2.git

# Apply patch for Ubuntu 24.04 / GCC 13 compatibility
cd Livox-SDK2
patch -p1 -i /tmp/livox-patch.patch

# Build and install the SDK
mkdir build
cd build
cmake ..
make -j"${BUILD_JOBS}"
make install
