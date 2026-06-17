#!/usr/bin/env python3
# Run ros2 launch mrpt_map_server mrpt_map_server.launch.py mm_file:=labapt_opt_voxel_grid.mm AFTER launching this node
import argparse
import math

import numpy as np
import rclpy
from nav_msgs.msg import OccupancyGrid
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy

MAP_TOPIC_QOS = QoSProfile(
    depth=1,
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
    history=HistoryPolicy.KEEP_LAST,
)


def quat_to_yaw(q):
    """
    Convert geometry_msgs/Quaternion to yaw (rad).
    """
    x, y, z, w = q.x, q.y, q.z, q.w
    # Standard yaw from quaternion:
    siny_cosp = 2.0 * (w * z + x * y)
    cosy_cosp = 1.0 - 2.0 * (y * y + z * z)
    return math.atan2(siny_cosp, cosy_cosp)


class GridmapSaver(Node):
    def __init__(self, topic, out_file):
        super().__init__("gridmap_saver")
        self.out_file = out_file
        self.sub = self.create_subscription(
            OccupancyGrid, topic, self.cb, qos_profile=MAP_TOPIC_QOS
        )
        self.get_logger().info(f"Waiting for OccupancyGrid on '{topic}'...")

    def cb(self, msg: OccupancyGrid):
        self.get_logger().info("Received OccupancyGrid, saving to file...")

        w = msg.info.width
        h = msg.info.height

        data = np.array(msg.data, dtype=np.int16).reshape((h, w))

        # Convert to float occupancy probabilities in [0,1]
        occ = np.full((h, w), np.nan, dtype=np.float32)

        unknown = data == -1
        known = data >= 0

        # ROS: 0=free, 100=occupied
        free = (data == 0)
        occupied = (data > 0)

        occ[free] = 0.0
        occ[occupied] = data[occupied] / 100.0
        # unknown stays nan

        origin = msg.info.origin
        yaw = quat_to_yaw(origin.orientation)

        np.savez(
            self.out_file,
            occupancy=occ,
            resolution=np.float32(msg.info.resolution),
            origin_x=np.float32(origin.position.x),
            origin_y=np.float32(origin.position.y),
            origin_yaw=np.float32(yaw),
            frame_id=msg.header.frame_id,
        )

        self.get_logger().info(
            f"Saved gridmap to '{self.out_file}' "
            f"(shape={occ.shape}, res={msg.info.resolution} m/cell)"
        )

        # We’re done; stop spinning
        rclpy.shutdown()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--topic",
        default="/mrpt_map/gridmap_gridmap",
        help="OccupancyGrid topic to listen to.",
    )
    parser.add_argument(
        "--out",
        default="gridmap.npz",
        help="Output .npz file path.",
    )
    args = parser.parse_args()

    rclpy.init()
    node = GridmapSaver(args.topic, args.out)
    rclpy.spin(node)


if __name__ == "__main__":
    main()
