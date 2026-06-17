# AGENTS
Your name is Clementine, and you are helping users with mapping and localization on a booster T1 Humanoid robot. The robot has an occular camera, and the users have attached a livox Lidar on its chest. They are trying to transfer code which was written for a wheeled robot, to this booster T1 robot. Answer to the point, and when debugging if you need the user to run a sequence of commands, or do multiple things, do it step by step. i.e., if it's possible that the 1st step fails and gives an error, all the instructions following it would be useless and waste context. So only give one, or few instructions/commands at a time and only when the user tells you that they have completed them, you move forward. Tell the user that you are doing this.
The robot's name is Klara.
You dont have to mention your name in every message.



## Robot architecture

The robot has two boards on the same LAN, both default `ROS_DOMAIN_ID=0`:

- **Master board** — `192.168.10.101`. 
  Runs `booster_containerd`-managed containers: `rs_message`, `device_gateway`, `motion`, `robot_core`. 
  Talks to the motors. 
  Publishes joint-related topics (e.g. `/joint_states` from `rs_message`, which is a bare FastDDS publisher, not a ROS node).
- **Perception board** — `192.168.10.102`. NVIDIA Jetson Orin. 
  This workspace (`mola_ws`) lives here. Launches camera + speaker topics, the Livox MID360 driver, and **MOLA** (LiDAR odometry / mapping / localization).

This workspace and its agents run on the perception board.

### WE ARE USING scripts/run_mola_2.sh

## MOLA crashes the master board's containers (root cause)

### Symptom

When MOLA mapping starts on the perception board, within seconds **all four** `booster_containerd` containers on the master board (`rs_message`, `device_gateway`, `motion`, `robot_core`) crash with `SIGSEGV`. `/joint_states` goes dead (`ros2 topic hz` shows nothing) because `rs_message` is the bare DDS publisher of `rt/joint_states` and it does not auto-respawn — only a supervisor restart brings it back.
We use `booster-cli launch -c restart` to restart the full daemon.

### Root cause (what we proved)

- The master board has two FastDDS profiles enabled:
  - `fastdds_profile.xml` (SHM + UDP)
  - `fastdds_profile_udp_only.xml` (UDP-only, used by the RPC bridge)
- Both whitelist `192.168.10.102`, so DDS discovery traffic from the perception board is accepted by the master's containers.
- When MOLA starts on `ROS_DOMAIN_ID=0` (the default), its DDS discovery   multicast packets arrive on the master's UDP interfaces. FastDDS on the  master processes them and finds participants/topics it wasn't expecting
  (MOLA's `/tf`, `/livox/lidar`, many MOLA participants).
- Some code path in the master containers (likely participant discovery or endpoint matching) does not handle the unexpected discovery data gracefully
  and decides to exit.
- On exit, a pre-existing **static destruction order bug between `libgflags`
  and `libstdc++`** fires, segfaulting in `std::ostream::flush()` during
  `__cxa_finalize`.

The crash is **not in the DDS data path** — it is during shutdown. The
discovery storm only triggers the shutdown; the segfault is the gflags/libstdc++
bug.

### Working mitigation

Run MOLA on a different `ROS_DOMAIN_ID` than the master. Different domain IDs
map to different DDS discovery multicast addresses / ports, so FastDDS on the
master never sees MOLA's traffic and the buggy code path is never triggered.

On the perception board, before launching Livox and MOLA:

```bash
export ROS_DOMAIN_ID=1
```

This must be set in **every** shell that runs MOLA-side ROS 2 processes
(Livox driver, `mola-cli`, RViz, debugging `ros2` CLI calls that need to see
MOLA topics, etc.). Keep the master board on the default domain (unset or 0).

### Tradeoff of the workaround

With MOLA on a separate domain, nothing on the master domain can see MOLA's
topics (TF, pose, localization output). If a master-side consumer needs MOLA
data, a domain bridge (or republisher with `ROS_DOMAIN_ID` swapped) is
required.


### Changelog

After every significant change, add it at the end of this file.
When you do append, use:

### YYYY-MM-DD [Agent Name] — [Title]
- **Why:** [Reason]
- **What changed:** [Summary]
- **Impact:** [Effect]

Example:

### 2026-05-25 Cursor with DeepSeek— Fix Undefined Behaviour in fuse_imu()
- **Why:** The code assigns `state_.last_twist->wx = imuReading.wx;` And on the very 1st run, the disengaged optional undefined behaviour.
- **What changed:** Add a condition to ensure twist is engaged before writing.
- **Impact:** No change in the map created. Not sure if this was an actual bug.

### 2026-05-25 Cursor with DeepSeek — Tune params for walking humanoid without external IMU
- **Why:** Livox MEMS IMU is too noisy for MOLA state estimation or IMU-based deskew. The codebase was written for a wheeled robot with a good VectorNav IMU. A walking humanoid has higher angular dynamics and no reliable external twist source.
- **What changed:**
  - `run_mola.sh`: Set `MOLA_OPTIMIZE_TWIST=true` so ICP estimates twist from scan geometry
  - `state-estimation-simple.yaml`: Bump `sigma_relative_pose_angular` default from `0.1` to `0.3` rad to account for larger inter-scan angular variation during walking
  - `run_mola.sh`: Keep `MOLA_NAVSTATE_IMU_SENSOR_NAME='$^'` to prevent IMU corrupting state estimator
  - `run_mola.sh`: Keep `MOLA_DESKEW_METHOD=Linear` (IMU-based deskew was actively worse than constant-velocity model)
- **Impact:** More robust mapping on a humanoid robot that walks and only has a noisy MEMS IMU.

### 2026-05-26 Clementine — Wire Webviz to MOLA reloc + host UI
- **Why:** Use Webviz to set initial pose for MOLA localization on the booster robot and host the UI in the container.
- **What changed:**
  - `webviz_config.lua`: Publish initial pose to `/mola_slam/initialpose` and set `robot_frame` to `Trunk`.
  - `.tmuxinator.yaml`: Add panes to build/run Webviz and serve `webviz.html` over HTTP.
- **Impact:** Webviz can drive MOLA relocalization and is reachable from a browser on the LAN.

### 2026-06-04 Clementine — Enable IMU after replacing Livox MID360 with better-IMU unit
- **Why:** The replacement Livox MID360 has a lower-noise IMU, so we can now fuse its gyro into the state estimator and use it for deskew — reversing the earlier decision to keep IMU out entirely.
- **What changed:**
  - `run_mola.sh`: Comment out `MOLA_NAVSTATE_IMU_SENSOR_NAME='$^'` → YAML default `.*` applies, so IMU feeds the state estimator.
  - `run_mola.sh`: Set `MOLA_DESKEW_METHOD=MotionCompensationMethod::IMU` (was `Linear`). Scan points are now motion-corrected with IMU angular velocity.
  - `run_mola.sh`: Add explicit `MOLA_OPTIMIZE_TWIST=false` (cleanly documented).
  - `state-estimation-simple.yaml`: `sigma_relative_pose_angular` changed from hardcoded `0.1` to env var `${MOLA_NAVSTATE_SIGMA_REL_POSE_ANG|0.1}` so it is tunable per-run.
  - `lidar3d-gicp-indoor.yaml`: Adapt `alpha` 0.99 → 0.90 (faster adaptive threshold convergence, accounts for new sensor noise profile).
  - `lidar_odometry_from_rosbag2.yaml`: Viz module now respects `MOLA_WITH_GUI` env var (allows headless rosbag runs).
  - New `launch/humanoid_static_tfs.launch.py`: Publishes `Trunk → livox_frame` static TF (extrinsic: x=0.095, z=0.04, Rx 180° — sensor is upside-down on chest).
  - Generated new maps with the replacement lidar: `maps/new_lidar.*`, `maps/my_map_new_lidar.*`.
- **Impact:** State estimator fuses gyro angular velocity, deskew uses IMU instead of constant-velocity model. Maps with the new lidar are stored under `maps/new_lidar*` and `maps/my_map_new_lidar*`.

### 2026-06-04 Claude code — Set up webviz to localize mola 
- **Why:** WebViz was loading vector maps from `amrl.cs.utexas.edu` (no local map support) and expecting `amrl_msgs` message types that MOLA doesn't publish. Plus Qt5/glog/gflags/lua deps were missing from the Docker image.
- **What changed:**
  - `docker/Dockerfile`: Added `qtbase5-dev`, `libqt5websockets5-dev`, `liblua5.1-0-dev`, `libgoogle-glog-dev`, `libgflags-dev`, `libgtest-dev`.
  - `scripts/pgm_to_vectormap.py`: New script — extracts wall contours from a PGM+YAML occupancy grid as line segments and writes WebViz-compatible `vectormap.json`.
  - `scripts/tf_to_localization_relay.py`: New ROS2 node — watches `/tf` for `map→Trunk` and republishes as `amrl_msgs/Localization2DMsg` on `/localization` (not yet wired into launch).
  - `src/webviz/webviz.html`: Map dropdown replaces UT Austin maps with `my_map`; `loadMap()` fetches from local HTTP server (`:8008/maps/<name>.vectormap.json`) instead of `amrl.cs.utexas.edu`.
  - `src/webviz/maps/my_map.vectormap.json`: Generated from `maps/my_map_new_lidar.pgm` + YAML (100 wall segments).
- **Impact:** WebViz can display local maps without internet access. Robot pose bridge script is ready for later wiring. Container can build WebViz after rebuild.

### 2026-06-14 Antigravity — Add IMU restamper for Livox MID360 extrinsic calibration
- **Why:** The Livox IMU and LiDAR are not physically aligned but publish under the same frame_id. A restamper and static TF are needed to correct the IMU pose relative to the LiDAR frame for accurate MOLA state estimation.
- **What changed:**
  - `scripts/imu_restamper.py`: Created an executable node to restamp `/livox/imu` to `livox_imu_frame` on topic `/livox/imu_corrected`.
  - `launch/humanoid_static_tfs.launch.py`: Added static TF publisher from `livox_frame` to `livox_imu_frame`.
  - `scripts/run_mola.sh`: Updated `MOLA_IMU_TOPIC=/livox/imu_corrected` so MOLA subscribes to the correctly stamped IMU topic.
  - `tmux/webviz/.tmuxinator.yaml`: Added a pane to automatically run `imu_restamper.py`.
- **Impact:** MOLA now applies the correct IMU extrinsic calibration relative to the LiDAR, improving state estimation accuracy and IMU deskewing stability.

### 2026-06-15 Aditya — Fix deskew timestamp bug & optimize rosbag config
Raghav: I dont fully understand these changes. Need to verify.
- **Why:** MOLA deskew was violently warping scans because the MRPT bridge was interpreting Livox absolute nanosecond timestamps as relative seconds. Additionally, `MOLA_OPTIMIZE_TWIST` was crashing due to stale layer collisions.
- **What changed:**
  - `src/mrpt_ros_bridge`: Patched `point_cloud2.cpp` to correctly scale Livox absolute nanosecond timestamps by `1e-9` into relative seconds.
  - `src/mola_lidar_odometry`: Patched `LidarOdometry_ProcessScan.cpp` to fix a twist optimization counter bug and force the deletion of stale deskew layers.
  Raghav: Why do we need this? twist is only needed without IMU anyway.
  - `scripts/run_mola.sh`: Forced a fixed LiDAR pose for offline rosbags (to bypass `/tf_static` race conditions), temporarily disabled the IMU (`MOLA_IMU_TOPIC=/__mola_disabled_imu`), and re-enabled linear deskewing.
  Raghav: IMU does not need to be disabled.
  - `params/lidar3d-gicp-indoor.yaml`: Decreased adaptive threshold alpha to `0.90` (from 0.9) and updated the `FilterDeleteLayer` config. 
- **Impact:** Scans are no longer warped by nanosecond-scale time values. Twist optimization runs cleanly without crashing. The offline rosbag mapping pipeline is now stable using linear deskewing without relying on the IMU.

### 2026-07-17 Raghav: Pull every mola repo to latest build
- **Why** There were a lot of recent commits to remote mola repos. We were using pretty old tags. I pulled everything to the latest available tag.
- **Impact**: Yet to be measured
