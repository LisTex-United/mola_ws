# MOLA — LiDAR Localization & Mapping

This workspace runs MOLA 3D LiDAR-based localization and mapping using a Livox MID360 sensor inside a Docker container.

---

## Quick Start

> All commands below are run **on the host** unless noted otherwise.

### 1. Build the container (first time or after Dockerfile changes)

```bash
./container build
```

### 2. Start the container

```bash
./container shell
```

> Open additional shells with `./container shell` in each terminal pane. Use `tmux` to manage panes.

---

## Running MOLA

All three commands below run **inside the container**.

### Step 1 — Start the Livox MID360 driver

```bash
ros2 launch livox_ros_driver2 msg_MID360_launch.py \
  publish_freq:=20.0 \
  frame_id:=livox_frame \
  xfer_format:=0
```

### Step 2 — Start MOLA

#### Localization mode (relocalization against a pre-built map)

```bash
./tmux/mola_launcher/run_mola.sh reloc
```

Then load your map:

```bash
ros2 service call /map_load mola_msgs/srv/MapLoad \
  "map_path: /home/ros/cobot_demo/labapt"
```

> Set the initial pose in the MOLA GUI or via `/mola_slam/initialpose`.

#### Mapping mode (live mapping from the running sensor)

```bash
./tmux/mola_launcher/run_mola.sh live
```

Save the map when done:

```bash
ros2 service call /map_save mola_msgs/srv/MapSave \
  "map_path: /home/ros/cobot_demo/my_map"
```

#### Mapping mode from a rosbag

```bash
./tmux/mola_launcher/run_mola.sh rosbag \
  /home/ros/cobot_demo/labapt_bag/labapt_bag_0.mcap \
  /home/ros/cobot_demo/labapt
```

---

## Rebuilding the ROS Workspace

Inside the container:

```bash
cd ~/cobot_demo
colcon build --symlink-install --cmake-args -DCMAKE_BUILD_TYPE=Release
```

---

## Troubleshooting

**Check running containers:**
```bash
docker ps
```

**Stop the container:**
```bash
./container stop
```

**Kill all ROS processes inside the container:**
```bash
killros2
```

**FastDDS shared memory errors on startup:**
```bash
fastdds shm clean
```
