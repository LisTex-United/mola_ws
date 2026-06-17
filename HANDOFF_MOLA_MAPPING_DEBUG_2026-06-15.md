# MOLA Mapping Debug Handoff - 2026-06-15

This document captures the state of the MOLA/Livox mapping investigation in `/home/booster/Workspace/mola_ws`. It is intended for a future agent or engineer to continue without repeating the same blind tests.

## Current Objective

The user wants to generate a correct map from the rosbag:

```text
/home/booster/mola_ws/maps/ahg_jun_12_bag_v2/ahg_jun_12_bag_v2_0.db3
```

The original symptom was that mapping looked good briefly, then localization/mapping started bouncing or moving in the wrong direction, especially around turns. IMU deskew failed earlier and sometimes crashed. Linear deskew looked bad before the timestamp fix.

## Current Best Run Configuration

The current intended rosbag mapping path is controlled by:

```text
scripts/run_mola.sh
```

Important detail: `MOLA_DESKEW_METHOD=None` appears as a global default near the top of `run_mola.sh`, but the `rosbag)` case overrides it. When running:

```bash
./scripts/run_mola.sh rosbag ./maps/ahg_jun_12_bag_v2/ahg_jun_12_bag_v2_0.db3 /home/booster/mola_ws/maps/ahg_jun_12_v2
```

the effective rosbag settings are:

```bash
export MOLA_IMU_TOPIC=/__mola_disabled_imu
export MOLA_DESKEW_METHOD=MotionCompensationMethod::Linear
export MOLA_OPTIMIZE_TWIST=true
export MOLA_USE_FIXED_LIDAR_POSE=true
export LIDAR_POSE_X=0.095
export LIDAR_POSE_Y=0
export LIDAR_POSE_Z=0.04
export LIDAR_POSE_YAW=90
export LIDAR_POSE_PITCH=0
export LIDAR_POSE_ROLL=180
export MOLA_MIN_XYZ_BETWEEN_MAP_UPDATES=0.25
export MOLA_MIN_ROT_BETWEEN_MAP_UPDATES=8
export MOLA_SIMPLEMAP_MIN_XYZ=0.35
export MOLA_SIMPLEMAP_MIN_ROT=10
```

The live process after the last rerun was confirmed to have:

```text
MOLA_DESKEW_METHOD=MotionCompensationMethod::Linear
MOLA_OPTIMIZE_TWIST=true
MOLA_IMU_TOPIC=/__mola_disabled_imu
MOLA_SCAN_POINT_STAMPS_ADJUST_METHOD=TimestampAdjustMethod::MiddleIsZero
MOLA_USE_FIXED_LIDAR_POSE=true
```

## Key Findings

### 1. The bag TF starts too late for the first lidar messages

The bag has `/tf_static`, `/livox/lidar`, and `/livox/imu`. The `/tf_static` message appears after the first lidar frame by roughly 83 ms.

Observed consequence before fixed-pose overrides:

```text
findOutSensorPose(label='lidar', livox_frame<-Trunk)
toIMU(): Assert condition failed: sensorPoseOK
```

The static transform decoded from the bag is:

```text
Trunk -> livox_frame
xyz = (0.095, 0, 0.04)
yaw=90 deg, pitch=0 deg, roll=180 deg
```

Fix/workaround in `run_mola.sh`: force fixed lidar pose for offline rosbag processing, so pose lookup does not depend on `/tf_static` arrival order.

### 2. IMU deskew is not currently usable for this bag

Using fixed IMU pose removed the startup exception, but IMU deskew still corrupted odometry. The run with:

```bash
MOLA_DESKEW_METHOD=MotionCompensationMethod::IMU
MOLA_USE_FIXED_IMU_POSE=true
IMU_POSE_YAW=90
IMU_POSE_ROLL=180
```

showed unstable z/pitch/roll and large yaw jumps early. Examples from the failed IMU run:

```text
progress ~25-37%
yaw jumps 43 deg -> -30 deg -> 86 deg -> 141 deg -> -160 deg -> -89 deg -> 177 deg
repeated MaxIterations and recovery ICP kind=1
```

Conclusion: IMU plumbing is no longer crashing, but IMU convention/gravity/extrinsic/timing is not validated. Keep IMU disabled for map-quality runs until a dedicated IMU validation is done.

### 3. Real deskew bug found: Livox point timestamp units in MRPT ROS bridge

This was the most concrete root-cause bug found.

Livox `PointCloud2` is PointXYZRTLT style. In local driver code:

```text
src/livox_ros_driver2/src/lddc.cpp
```

`timestamp` field is defined as `FLOAT64`, and filled from `pkg.points[i].offset_time`:

```cpp
cloud.fields[6].name = "timestamp";
cloud.fields[6].datatype = PointField::FLOAT64;
point.timestamp = static_cast<double>(pkg.points[i].offset_time);
```

`offset_time` is absolute nanoseconds:

```cpp
point.offset_time = pkt.time_stamp + i * pkt.point_interval;
```

Before the patch, MRPT bridge read `FLOAT64` timestamps as seconds. It did subtract the first timestamp for absolute-looking values, but the relative delta remained in nanoseconds. MOLA deskew then interpreted those deltas as seconds, causing massive scan warping.

Fix applied in nested repo:

```text
src/mrpt_ros_bridge/ros2bridge/src/point_cloud2.cpp
```

Patch behavior:

- Compute the ROS header stamp in nanoseconds.
- If the point timestamp is within 10 seconds of the header stamp in nanosecond space, treat it as Livox absolute nanoseconds.
- Convert `(t - baseTimeStamp)` by `1e-9` before storing the point relative time.
- Apply this in both `CPointsMapXYZIRT` and generic point map conversion paths.

Rebuilt successfully:

```bash
./container cmd "cd /home/booster/mola_ws && colcon build --symlink-install --packages-select mrpt_libros_bridge"
```

Build result:

```text
Summary: 1 package finished [13.2s]
```

The GCC ABI notes in stderr were warnings/notes, not a build failure.

### 4. `MOLA_OPTIMIZE_TWIST=true` had a code bug and stale-layer issue

The original `optimize_twist` path could crash/assert and also re-run the second pass over stale generated deskew layers.

Fix applied in nested repo:

```text
src/mola_lidar_odometry/module/src/LidarOdometry_ProcessScan.cpp
```

Changes:

- Corrected counter mutation:

```cpp
params_.optimize_twist_max_corrections++;
```

became:

```cpp
twistCorrectionCount++;
```

- Before re-applying the second pass after twist correction, stale generated layers are cleared:

```cpp
observation->layers.erase("decimated_for_map");
observation->layers.erase("decimated_for_icp");
if (auto it = observation->layers.find("observation");
    it != observation->layers.end() && it->second) {
  it->second->clear();
}
```

- ICP log was raised from debug to info, making tmux diagnosis possible:

```cpp
MRPT_LOG_INFO_FMT("ICP ...")
```

This package was rebuilt earlier successfully with `colcon build --symlink-install --packages-select mola_lidar_odometry`.

### 5. FilterDeleteLayer needed to remove generated deskew layer names

Current `params/lidar3d-gicp-indoor.yaml` removes both old and new layer names before second-pass deskew:

```yaml
pointcloud_layer_to_remove:
  [
    "decimated_map",
    "decimated_icp",
    "decimated_for_map",
    "decimated_for_icp",
  ]
```

This avoids stale output layer accumulation/collision when the twist optimization hook re-runs filters.

### 6. Zero-goodness ICP is not fused, but it can still indicate a dangerous segment

MOLA checks:

```cpp
const bool icpIsGood = (out.goodness >= params_.min_icp_goodness);
```

Configured default:

```yaml
min_icp_goodness: ${MOLA_MINIMUM_ICP_QUALITY|0.50}
```

So `goodness=0.00%` frames are not fused into state or map. However, bursts of zero/low goodness indicate ICP is struggling and should be inspected in the final map for duplicate walls or kinks.

## Latest Observed Run Behavior

After timestamp patch and linear deskew:

- Startup environment was correct: Linear deskew + optimize twist + IMU disabled.
- `/livox/imu` appears as unhandled, expected because `MOLA_IMU_TOPIC=/__mola_disabled_imu`.
- Early ICP goodness oscillated between low and high, but pose increments remained small.
- Around 19.5% there was a loss/recovery segment:

```text
goodness=0.00%
kind=1 recovery
MaxIterations
```

- It recovered afterward. By roughly 23-26% it was back to smoother ICP:

```text
goodness ~85-95%
yaw progression smooth, around -30 deg to -58 deg during the turn
```

This is materially better than the IMU deskew run. It is not yet proven to produce a correct final map. Let it finish and inspect the map for visible tearing, duplicate walls, or a pose kink near the 19.5% segment.

## Commands For Future Diagnosis

List tmux sessions in container:

```bash
./container cmd "tmux ls"
```

Inspect the active MOLA process:

```bash
./container cmd "ps -ef | grep '[m]ola-cli'"
```

Get the active rosbag MOLA PID:

```bash
./container cmd "pgrep -af 'mola-cli .*lidar_odometry_from_rosbag2.yaml'"
```

Inspect live process environment, replacing PID:

```bash
./container cmd "tr '\0' '\n' < /proc/<PID>/environ | grep -E '^(MOLA_DESKEW_METHOD|MOLA_OPTIMIZE_TWIST|MOLA_IMU_TOPIC|MOLA_USE_FIXED_LIDAR_POSE|LIDAR_POSE|MOLA_SCAN_POINT_STAMPS|MOLA_INPUT_ROSBAG2)' | sort"
```

Capture filtered MOLA logs from tmux:

```bash
./container cmd "tmux capture-pane -t testing:0.0 -p -S -300 | grep -E 'Dataset replay progress|ICP \(kind|MaxIterations|goodness=0|kind=1|Saving final|End of dataset|Shutdown requested|ERROR|WARN|Exception|FilterDeskew' | tail -160"
```

Check bag metadata:

```bash
./container cmd "cd /home/booster/mola_ws && ros2 bag info maps/ahg_jun_12_bag_v2"
```

Known bag info:

```text
Files: ahg_jun_12_bag_v2_0.db3
Bag size: 567.2 MiB
Duration: 124.084672540s
Messages: 15409
Topics:
  /tf_static: tf2_msgs/msg/TFMessage, Count 1
  /livox/lidar: sensor_msgs/msg/PointCloud2, Count 2261
  /livox/imu: sensor_msgs/msg/Imu, Count 13147
```

## Modified Files And Intent

### Top-level workspace

```text
scripts/run_mola.sh
```

Purpose:

- Correct workspace source path.
- Use `/home/booster/mola_ws/params` in container.
- Use `Trunk` as base link.
- Disable unreliable external odom/REP105 assumptions for this offline map run.
- Use fixed lidar pose in rosbag mode.
- Use corrected linear deskew with twist optimization in rosbag mode.
- Disable IMU topic in rosbag mode.
- Save trajectory output and simplemap output.
- Slow rosbag playback with `MOLA_TIME_WARP=0.15` and 40 Hz execution target.
- Use deterministic keyframe thresholds.

```text
params/lidar3d-gicp-indoor.yaml
```

Purpose:

- Lower adaptive threshold alpha default from 0.99 to 0.90.
- Add comments around timestamp adjustment.
- Remove both old and current generated deskew layer names in `FilterDeleteLayer`.

### Nested repo: `src/mrpt_ros_bridge`

```text
ros2bridge/src/point_cloud2.cpp
```

Purpose:

- Convert Livox-style `FLOAT64` absolute nanosecond point timestamps to relative seconds before MOLA deskew.
- This is the main concrete deskew bug fix.

### Nested repo: `src/mola_lidar_odometry`

```text
module/src/LidarOdometry_ProcessScan.cpp
```

Purpose:

- Fix twist correction counter mutation.
- Clear generated deskew layers before second-pass re-run during twist optimization.
- Raise ICP log to INFO.

Note: `src/mola_lidar_odometry` has other modified files that were not touched in this debug thread:

```text
module/src/LidarOdometry_GUI.cpp
module/src/LidarOdometry_InitialLocalization.cpp
module/src/LidarOdometry_Relocalization.cpp
```

Do not revert those unless the user explicitly asks and you first inspect ownership.

## Backups Created

Top-level script backups:

```text
scripts/run_mola.sh.codex-backup-20260615-lidar-only
scripts/run_mola.sh.codex-backup-20260615-fixed-thresholds
scripts/run_mola.sh.codex-backup-20260615-before-fixed-lidar-pose
scripts/run_mola.sh.codex-backup-20260615-before-lidar-yaw-plus90
scripts/run_mola.sh.codex-backup-20260615-before-disable-bad-imu
scripts/run_mola.sh.codex-backup-20260615-before-fixed-imu-deskew
scripts/run_mola.sh.codex-backup-20260615-before-revert-failed-imu-deskew
scripts/run_mola.sh.codex-backup-20260615-before-reenable-linear-deskew
```

Pipeline backup:

```text
params/lidar3d-gicp-indoor.yaml.codex-backup-20260615
```

Odometry source backup:

```text
src/mola_lidar_odometry/module/src/LidarOdometry_ProcessScan.cpp.codex-backup-20260615
```

MRPT bridge backup:

```text
src/mrpt_ros_bridge/ros2bridge/src/point_cloud2.cpp.codex-backup-20260615-livox-timestamp-scale
```

## Build State

Rebuilt successfully during this session:

```bash
./container cmd "cd /home/booster/mola_ws && colcon build --symlink-install --packages-select mola_lidar_odometry"
./container cmd "cd /home/booster/mola_ws && colcon build --symlink-install --packages-select mrpt_libros_bridge"
```

If future changes touch nested repos, rebuild the relevant package before retesting. The container path is `/home/booster/mola_ws`; host path is `/home/booster/Workspace/mola_ws`.

## Lessons Learned

1. Do not trust the apparent `MOLA_DESKEW_METHOD` near the top of `run_mola.sh` without checking the `case "$MODE"` override. `rosbag)` overrides global defaults.

2. A run can appear stable in the GUI while ICP logs reveal low-goodness or recovery segments. Always inspect tmux logs with progress and ICP quality.

3. High ICP goodness can still be misleading if ICP has locked onto a wrong local minimum. Look for sudden yaw/translation jumps and `MaxIterations`, not goodness alone.

4. `goodness=0.00%` frames are rejected by `min_icp_goodness=0.50`, but the surrounding recovery can still leave map artifacts. Inspect the final map around those timestamps/progress percentages.

5. For this Livox bag, IMU deskew is not ready. Fixed IMU pose fixed the `sensorPoseOK` exception but not the motion compensation correctness.

6. The main deskew bug was not in MOLA ICP tuning; it was in ROS bridge interpretation of Livox per-point timestamp units.

7. The first lidar frame can arrive before `/tf_static`; fixed pose is required for robust offline replay unless the bag is preprocessed/reordered.

8. `apply_patch` may fail in this workspace because sandbox enforcement hits `/home/booster/.codex` crossing a writable symlink. Previous edits were done with escalated scripted writes after backups.

## Recommended Next Steps

1. Let the current linear-deskew run finish.

2. Inspect generated outputs:

```text
/home/booster/mola_ws/maps/ahg_jun_12_v2.simplemap
/home/booster/mola_ws/maps/ahg_jun_12_v2.mm
/home/booster/mola_ws/maps/ahg_jun_12_v2_trajectory.tum
```

3. Pay special attention to the map around the observed loss/recovery segment near 19.5% of the bag.

4. If the final map still has tearing or double walls, next engineering changes should be guardrails, not random deskew toggles:

- Consider raising `MOLA_MINIMUM_ICP_QUALITY` to 0.60 for mapping runs.
- Consider requiring `termReason != MaxIterations` before map insertion, or add a stricter mapping-only acceptance gate.
- Consider reducing map update during high angular velocity if artifacts persist.
- Consider feeding a real odometry prior if one exists; pure ICP remains fragile through ambiguous turns/corridors.

5. Do not re-enable IMU deskew until a separate validation verifies:

- IMU frame convention relative to `Trunk` and `livox_frame`.
- Gravity sign expected by `FilterDeskew` (`gravity_vector` default is `[0,0,-9.81]`).
- IMU timestamp alignment against lidar header and point timestamps.
- Bias assumptions and whether acceleration is in the expected body frame.

6. If future agents modify the timestamp bridge patch, keep support for generic floating timestamp fields in seconds. The patch should only scale values that look like Livox absolute nanoseconds near the ROS header stamp.

## Current Open Questions

- Did the final map from the latest linear-deskew run finish cleanly, and is it visually correct?
- Does the 19.5% loss/recovery segment leave a visible artifact?
- Are the remaining low-goodness oscillations due to environment ambiguity, deskew still imperfect, or overly permissive ICP/map update settings?
- Would a real wheel/leg odometry prior be available to prevent turn ambiguity?

## Short Summary For A Future Agent

The actual bug found was Livox `FLOAT64` point timestamps being interpreted as seconds instead of absolute nanoseconds in `mrpt_ros_bridge`. That made deskew warp scans badly. The bridge is patched and rebuilt. Current best run is fixed lidar pose, IMU disabled, linear deskew, optimize twist enabled. The run is much better but not yet validated; inspect final map and especially the segment near 19.5% where ICP briefly lost and recovered.
