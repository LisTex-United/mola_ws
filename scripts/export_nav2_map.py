#!/usr/bin/env python3
"""Export a Nav2-compatible map (PGM + YAML) from an OccupancyGrid topic or .npz.

Does not require nav2_map_server. Typical workflow:

  # Terminal 1
  ros2 launch mrpt_map_server mrpt_map_server.launch.py \\
    mm_file:=/home/booster/mola_ws/ahg_gridmap.mm frame_id:=map

  # Terminal 2
  python3 scripts/export_nav2_map.py \\
    --topic /mrpt_map/gridmap_gridmap \\
    --output /home/booster/mola_ws/maps/ahg_nav2

Or from an existing .npz (from save_mola_map.py):
  python3 scripts/export_nav2_map.py --npz gridmap.npz --output maps/ahg_nav2
"""
from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

import numpy as np

try:
    import rclpy
    from nav_msgs.msg import OccupancyGrid
    from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
    from rclpy.wait_for_message import wait_for_message
except ImportError as exc:
    rclpy = None
    OccupancyGrid = None
    wait_for_message = None
    _RCLPY_IMPORT_ERROR = exc
else:
    _RCLPY_IMPORT_ERROR = None

# Match mrpt_map_server: rclcpp::QoS(KeepLast(1)).transient_local().reliable()
MAP_TOPIC_QOS = QoSProfile(
    depth=1,
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
    history=HistoryPolicy.KEEP_LAST,
)


def quat_to_yaw(q) -> float:
    x, y, z, w = q.x, q.y, q.z, q.w
    return math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def occupancy_to_pgm(
    data: np.ndarray,
    mode: str,
    *,
    free_thresh: float,
    occupied_thresh: float,
) -> np.ndarray:
    """Convert OccupancyGrid cells to PGM pixels (matches nav2_map_server map_io.cpp)."""
    h, w = data.shape
    free_int = int(round(free_thresh * 100.0))
    occupied_int = int(round(occupied_thresh * 100.0))

    # Image row 0 is the top; OccupancyGrid row 0 is the bottom (same as map_saver).
    pixels = np.zeros((h, w), dtype=np.uint8)

    for y in range(h):
        grid_row = data[h - 1 - y]
        for x in range(w):
            cell = int(grid_row[x])

            if mode == "trinary":
                if cell < 0 or cell > 100:
                    pixels[y, x] = 205
                elif cell <= free_int:
                    pixels[y, x] = 254
                elif cell >= occupied_int:
                    pixels[y, x] = 0
                else:
                    pixels[y, x] = 205
            elif mode == "scale":
                if cell < 0 or cell > 100:
                    pixels[y, x] = 205
                else:
                    pixels[y, x] = int(round(254.0 * (100.0 - cell) / 100.0))
            elif mode == "raw":
                if cell < 0 or cell > 100:
                    pixels[y, x] = 205
                else:
                    pixels[y, x] = int(round(cell / 100.0 * 255.0))
            else:
                raise ValueError(f"Unknown mode: {mode}")

    return pixels


def write_nav2_map(
    output_base: Path,
    data: np.ndarray,
    resolution: float,
    origin_x: float,
    origin_y: float,
    origin_yaw: float,
    *,
    mode: str = "trinary",
    negate: int = 0,
    occupied_thresh: float = 0.65,
    free_thresh: float = 0.25,
) -> tuple[Path, Path]:
    output_base = output_base.expanduser().resolve()
    output_base.parent.mkdir(parents=True, exist_ok=True)

    pgm_path = output_base.with_suffix(".pgm")
    yaml_path = output_base.with_suffix(".yaml")

    pixels = occupancy_to_pgm(
        data, mode, free_thresh=free_thresh, occupied_thresh=occupied_thresh
    )
    h, w = pixels.shape
    print(
        f"  PGM pixels: free={int((pixels == 254).sum())} "
        f"occupied={int((pixels == 0).sum())} "
        f"unknown={int((pixels == 205).sum())}",
        flush=True,
    )

    with open(pgm_path, "wb") as f:
        f.write(f"P5\n# CREATOR: export_nav2_map.py\n{w} {h}\n255\n".encode("ascii"))
        f.write(pixels.tobytes())

    yaml_text = (
        f"image: {pgm_path.name}\n"
        f"resolution: {resolution:.6f}\n"
        f"origin: [{origin_x:.6f}, {origin_y:.6f}, {origin_yaw:.6f}]\n"
        f"negate: {negate}\n"
        f"occupied_thresh: {occupied_thresh:.3f}\n"
        f"free_thresh: {free_thresh:.3f}\n"
        f"mode: {mode}\n"
    )
    yaml_path.write_text(yaml_text)

    return pgm_path, yaml_path


def from_npz(npz_path: Path) -> tuple[np.ndarray, float, float, float, float]:
    data = np.load(npz_path)
    occ = data["occupancy"].astype(np.float32)
    res = float(data["resolution"])
    ox = float(data["origin_x"])
    oy = float(data["origin_y"])
    yaw = float(data["origin_yaw"])

    grid = np.full(occ.shape, -1, dtype=np.int16)
    known = ~np.isnan(occ)
    grid[known & (occ <= 0.0)] = 0
    grid[known & (occ > 0.0)] = np.round(np.clip(occ[known & (occ > 0.0)], 0.0, 1.0) * 100.0).astype(
        np.int16
    )
    return grid, res, ox, oy, yaw


def from_occupancy_grid(msg: OccupancyGrid) -> tuple[np.ndarray, float, float, float, float]:
    w = msg.info.width
    h = msg.info.height
    data = np.array(msg.data, dtype=np.int16).reshape((h, w))
    origin = msg.info.origin
    return data, msg.info.resolution, origin.position.x, origin.position.y, quat_to_yaw(origin.orientation)


def receive_occupancy_grid(topic: str, timeout_sec: float) -> OccupancyGrid:
    """Receive one latched OccupancyGrid (mrpt_map_server uses transient_local)."""
    rclpy.init()
    node = rclpy.create_node("export_nav2_map")
    domain = os.environ.get("ROS_DOMAIN_ID", "0")
    print(
        f"Waiting up to {timeout_sec:.0f}s for '{topic}' "
        f"(ROS_DOMAIN_ID={domain}, transient_local)...",
        flush=True,
    )
    try:
        ok, msg = wait_for_message(
            OccupancyGrid,
            node,
            topic,
            qos_profile=MAP_TOPIC_QOS,
            time_to_wait=timeout_sec,
        )
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

    if not ok or msg is None:
        raise TimeoutError(
            f"No message on '{topic}' within {timeout_sec:.0f}s.\n"
            "Checks:\n"
            f"  - Same ROS_DOMAIN_ID in both terminals (current: {domain})\n"
            "  - mrpt_map_server is running:\n"
            "      ros2 launch mrpt_map_server mrpt_map_server.launch.py mm_file:=... frame_id:=map\n"
            "  - Topic is publishing:\n"
            f"      ros2 topic echo --once {topic} nav_msgs/msg/OccupancyGrid "
            "--qos-durability transient_local\n"
            "  - This script is up to date (subscription QoS must be transient_local):\n"
            f"      ros2 topic info -v {topic}"
        )
    return msg


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--topic", help="OccupancyGrid topic (requires ROS 2)")
    src.add_argument("--npz", type=Path, help="Gridmap .npz from save_mola_map.py")
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        required=True,
        help="Output base path without extension (writes .pgm and .yaml)",
    )
    parser.add_argument("--mode", choices=("trinary", "scale", "raw"), default="trinary")
    parser.add_argument("--occupied-thresh", type=float, default=0.65)
    parser.add_argument(
        "--free-thresh",
        type=float,
        default=0.25,
        help="Nav2 free threshold (default 0.25, same as map_saver_cli)",
    )
    parser.add_argument("--negate", type=int, choices=(0, 1), default=0)
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="Seconds to wait for the OccupancyGrid when using --topic (default: 30)",
    )
    args = parser.parse_args()

    if args.npz is not None:
        grid, res, ox, oy, yaw = from_npz(args.npz)
    else:
        if rclpy is None:
            print(f"ROS 2 Python bindings not available: {_RCLPY_IMPORT_ERROR}", file=sys.stderr)
            return 1
        try:
            msg = receive_occupancy_grid(args.topic, args.timeout)
        except TimeoutError as exc:
            print(exc, file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            return 130
        grid, res, ox, oy, yaw = from_occupancy_grid(msg)

    pgm_path, yaml_path = write_nav2_map(
        args.output,
        grid,
        res,
        ox,
        oy,
        yaw,
        mode=args.mode,
        negate=args.negate,
        occupied_thresh=args.occupied_thresh,
        free_thresh=args.free_thresh,
    )
    print(f"Wrote {pgm_path}")
    print(f"Wrote {yaml_path}")
    print(f"  resolution={res} m, origin=[{ox:.3f}, {oy:.3f}, {yaw:.3f}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
