### Steps taken by Raghav to run

 - Add the lidar port to eth0: `sudo ip addr add 192.168.1.102/24 dev eth0` (outside the container)
 alias `add_lidar`

 All the following inside the container:
 - `export ROS_DOMAIN_ID=1` (to keep it different from robot_state `rs_message`) (Do it in all terminals) 
 - `ros2 launch livox_ros_driver2 msg_MID360_launch.py publish_freq:=20.0 frame_id:=livox_frame xfer_format:=0`
 - `ros2 launch launch/humanoid_static_tfs.launch.py`
 - `./scripts/run_mola.sh live`
 - `ros2 service call /map_save mola_msgs/srv/MapSave "map_path: ./ahg"`

#### VNC (for MolaViz / RViz GUI)

TurboVNC is set up inside the container via `scripts/vnc`.

**Start the server (inside container):**
```bash
vnc start
# TurboVNC started on display :1, port 5901
# Connect with: vncviewer <robot-ip>:5901
```

**Connect from your machine:**
- Use TurboVNC Viewer: connect to `100.79.180.53:5901` (This is the tailscale IP)

**Before running any GUI tool** (MolaViz, RViz), set `DISPLAY` in that terminal:
```bash
export DISPLAY=:1
```

**Other commands:**
```bash
./scripts/vnc status   # check if running
./scripts/vnc stop     # stop the server
```


#### Localization

 1. `./scripts/run_mola.sh reloc` — starts MOLA inactive, waiting for map
 2. `ros2 service call /map_load mola_msgs/srv/MapLoad "map_path: '/home/booster/mola_ws/ahg'"` — load the map
 3. 2D pose estimate on rviz/webviz
 4. `./run_localization.sh` — activate MOLA (sets `active: true`); must happen before sending initial pose
 <!-- 4. Send initial pose — either via RViz "2D Pose Estimate" tool (recommended), or manually:
 ```
 ros2 topic pub /mola_slam/initialpose geometry_msgs/PoseWithCovarianceStamped \
  "{header: {frame_id: 'map'}, \
    pose: {pose: {position: {x: 0.0, y: 0.0, z: 0.0}, \
                  orientation: {x: 0.0, y: 0.0, z: 0.0, w: 1.0}}, \
           covariance: [0.5, 0, 0, 0, 0, 0, \
                        0, 0.5, 0, 0, 0, 0, \
                        0, 0, 0.5, 0, 0, 0, \
                        0, 0, 0, 0.1, 0, 0, \
                        0, 0, 0, 0, 0.1, 0, \
                        0, 0, 0, 0, 0, 0.1]}}" \
  --once 
 ```-->
 After a successful ICP match (1-2 scans), MOLA starts publishing `map → Trunk` on `/tf`.

#### Converting to 2D occupancy gridmap (for RViz visualization)

```bash
sm2mm \
  -i /home/booster/mola_ws/maps/ahg_may_25.simplemap \
  -o /home/booster/mola_ws/maps/ahg_may_25_gridmap.mm \
  -p /home/booster/mola_ws/params/sm2mm_gridmap_ahg.yaml \
  -l /home/booster/mola_ws/install/mola_metric_maps/lib/libmola_metric_maps.so
```

Then serve it:
```bash
ros2 launch mrpt_map_server mrpt_map_server.launch.py mm_file:=/home/booster/mola_ws/maps/ahg_may_25_gridmap.mm
```

View in RViz on topic `/mrpt_map/gridmap_gridmap` (already configured in `rviz/mola_reloc.rviz`).

#### Export Nav2 map (PGM + YAML)

The MOLA container does not include Nav2 by default. Use the repo script (no `nav2_map_server` needed):

```bash
# With mrpt_map_server running (see above):
python3 scripts/export_nav2_map.py \
  --topic /mrpt_map/gridmap_gridmap \
  --output /home/booster/mola_ws/maps/ahg_nav2
```

Or install map_saver in the container: `sudo apt install ros-humble-nav2-map-server`

Notes:
- `ahg.mm` / `ahg.simplemap` — used by MOLA for localization (`/map_load`)
- `ahg_gridmap.mm` — used only for RViz visualization (2D occupancy grid)
- Slice height tuned in `params/sm2mm_gridmap_ahg.yaml` (`slice_z_min: -0.80`, `slice_z_max: -0.20`)
  — captures 0.2–0.8 m above floor (Trunk origin is ~1 m above floor)

#### Mapping with a rosbag (offline, higher quality)

Preferred over live mapping — lets you re-run MOLA with different parameters without re-walking the space.

**Phase 1 — Record the bag** (robot must be live):

Run these first, then start recording:
```bash
ROS_DOMAIN_ID=1 ros2 launch livox_ros_driver2 msg_MID360_launch.py publish_freq:=20.0 frame_id:=livox_frame xfer_format:=0
ROS_DOMAIN_ID=1 ros2 launch launch/humanoid_static_tfs.launch.py
```

Then record (walk the space while this runs):
```bash
ROS_DOMAIN_ID=1 ros2 bag record -o maps/my_map_bag /livox/lidar /livox/imu /tf /tf_static
``

Stop with `Ctrl+C` when done. Important:
- `/livox/imu` must be included for IMU-based deskewing
- `humanoid_static_tfs` must be running so `Trunk → livox_frame` is captured in `/tf_static`

**Phase 2 — Process the bag** (run in VNC for GUI):

```bash
ROS_DOMAIN_ID=1 ./scripts/run_mola.sh rosbag \
  ./maps/my_map_bag/my_map_bag_0.db3 \
  /home/booster/mola_ws/maps/my_map
```

MOLA runs at 0.5× speed for higher accuracy. Watch the 3D map build in MolaViz.
When the bag ends ("End of dataset reached!"), close with `Ctrl+C`.

Output files:
- `maps/my_map.simplemap` — used by MOLA for localization
- `maps/my_map.mm` — local metric map (for `mm-viewer`)

**Viewing map files with mm-viewer:**

```bash
# View the local metric map (requires mola_metric_maps plugin):
mm-viewer -l install/mola_metric_maps/lib/libmola_metric_maps.so maps/my_map.mm

# View the 2D gridmap (no plugin needed):
mm-viewer my_map_gridmap.mm
```

**Phase 3 — Build 2D gridmap for RViz** (run from `mola_ws` directory):

```bash
cd /home/booster/mola_ws
sm2mm \
  -i maps/my_map.simplemap \
  -o maps/my_map_gridmap.mm \
  -p params/sm2mm_gridmap_ahg.yaml \
  -l install/mola_metric_maps/lib/libmola_metric_maps.so
```

#### WebViz — browser-based localization

WebViz is a web-based robot visualizer that lets you set the initial pose
for MOLA relocalization from a browser (no RViz needed).

**One-time setup (after making a new map):**

1. Export PGM for the map you want to use (e.g. `my_map_new_lidar`):
```bash
ros2 launch mrpt_map_server mrpt_map_server.launch.py mm_file:=/home/booster/mola_ws/maps/my_map_new_lidar_gridmap.mm
# In another terminal:
python3 scripts/export_nav2_map.py --topic /mrpt_map/gridmap_gridmap --output /home/booster/mola_ws/maps/my_map_new_lidar
```

2. Generate the vectormap for WebViz:
```bash
python3 scripts/pgm_to_vectormap.py maps/my_map_new_lidar.yaml -o src/webviz/maps/my_map.vectormap.json
```

3. make sure webviz is built inside the container
 
**Every time you localize with WebViz:**

1. Start the WebSocket server:
```bash
ROS_DOMAIN_ID=1 cd ~/mola_ws/src/webviz && ./bin/websocket --config_file=config/webviz_config.lua
```

2. Serve the HTML UI:
```bash
python3 -m http.server 8008 --directory /home/booster/mola_ws/src/webviz
```

3. Open browser at `http://<robot-ip>:8008/webviz.html`
for tailscale: http://100.79.180.53:8008/webviz.html

4. Make sure the correct map is selected, then enter robot IP and click **Connect**

5. Start MOLA localization (load map + activate) as described in the Localization section above

6. **Shift+click** on the map to set initial pose → WebViz publishes to `/mola_slam/initialpose` → MOLA relocalizes


### Steps taken by Raghav for LoopClosure:

```
SAVE_3D_SCENES=true \
SAVE_3D_SCENES_PER_ITER=true \
MOLA_LC_SENSOR_FILTER_MIN_RANGE=0.3 \
MOLA_LC_SENSOR_FILTER_MAX_RANGE=30.0 \
LC_SELECTION_VERBOSE=true \
MAX_LC_CANDIDATES=50 \
MIN_FRAMES_BETWEEN_LC=30 \
MAX_LC_OPTIMIZATION_ROUNDS=30 \
LC_OPTIMIZE_EVERY_N=0 \
MIN_ICP_QUALITY=0.70 \
LC_ICP_INITIAL_SIGMA=1.0 \
LC_ICP_FINAL_SIGMA=0.10 \
MIN_LC_DISTANCE=0.25 \
MAX_LC_DISTANCE=3.5 \
INPUT_ODOMETRY_NOISE_XYZ_PER_M=0.04 \
INPUT_ODOMETRY_NOISE_ANG_DEG_PER_M=0.04 \
MOLA_DESKEW_METHOD=MotionCompensationMethod::Linear \
mola-sm-lc-cli \
  -p /home/booster/mola_ws/src/mola_sm_loop_closure/pipelines/loop-closure-lidar3d-gicp.yaml \
  -i /home/booster/mola_ws/maps/ahg_jun_10_v2.simplemap \
  -o /home/booster/mola_ws/maps/ahg_jun_10_v2_lc.simplemap
```

`cd /home/booster/mola_ws/maps/ahg_jun_10_v2_Images`

`sm2mm -i /home/booster/mola_ws/maps/ahg_jun_10_v2_lc.simplemap -o /home/booster/mola_ws/maps/ahg_jun_10_v2_lc.mm -p /home/booster/mola_ws/src/mp2p_icp/demos/sm2mm_pointcloud_voxelize.yaml`

`mm-viewer`

USE_GNSS=false \
LC_MAX_SENSOR_RANGE=20 \
LC_RANGE_MAX=20.0 \
LC_SELECTION_VERBOSE=true \
MAX_NUMBER_LC=500 \
MAX_LC_PER_SUBMAP=4 \
SUBMAP_MIN_ABS_LENGTH=15 \
SUBMAP_MAX_ABS_LENGTH=80 \
SUBMAP_MAX_RELATIVE_LENGTH=0.25 \
MAX_LC_OPTIMIZATION_ROUNDS=30 \
LC_OPTIMIZE_EVERY_N=0 \
LC_MIN_ICP_QUALITY=0.70 \
MOLA_MAX_ICP_ITERATIONS=200 \
MOLA_DESKEW_METHOD=MotionCompensationMethod::Linear \
mola-sm-lc-cli \
-p /home/booster/mola_ws/src/mola_sm_loop_closure/pipelines/loop-closure-lidar3d-gicp.yaml \
-i /home/booster/mola_ws/maps/ahg_jun_12.simplemap \
-o /home/booster/mola_ws/maps/ahg_jun_12_lc.simplemap


sm2mm \
-i /home/booster/mola_ws/maps/ahg_jun_12_lc.simplemap \
-o /home/booster/mola_ws/maps/ahg_jun_12_lc.mm \
-p /home/booster/mola_ws/src/mp2p_icp/demos/sm2mm_pointcloud_voxelize.yaml


sm2mm \
--externals-dir /home/booster/mola_ws/maps/ahg_jun_12_Images \
-i /home/booster/mola_ws/maps/ahg_jun_12_lc.simplemap \
-o /home/booster/mola_ws/maps/ahg_jun_12_lc.mm \
-p /home/booster/mola_ws/src/mp2p_icp/demos/sm2mm_pointcloud_voxelize.yaml
