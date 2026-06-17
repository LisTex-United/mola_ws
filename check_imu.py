#!/usr/bin/env python3
# Check clock sync between lidar and imu
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Imu, PointCloud2
import message_filters

class ExactSyncChecker(Node):
    def __init__(self):
        super().__init__('exact_sync_checker')
        
        # Subscribe to both topics
        self.imu_sub = message_filters.Subscriber(self, Imu, '/livox/imu')
        self.lidar_sub = message_filters.Subscriber(self, PointCloud2, '/livox/lidar')
        
        # Match packets that are closest in time (slop = 0.1 seconds)
        self.ts = message_filters.ApproximateTimeSynchronizer(
            [self.lidar_sub, self.imu_sub], 
            queue_size=10, 
            slop=0.1
        )
        self.ts.registerCallback(self.sync_callback)
        self.get_logger().info("Synchronizer initialized. Awaiting matched pairs...")

    def sync_callback(self, lidar_msg, imu_msg):
        lidar_ts = lidar_msg.header.stamp.sec + lidar_msg.header.stamp.nanosec * 1e-9
        imu_ts = imu_msg.header.stamp.sec + imu_msg.header.stamp.nanosec * 1e-9
        diff = lidar_ts - imu_ts
        
        print(f"Matched Frame -> LiDAR: {lidar_ts:.6f} | IMU: {imu_ts:.6f} | True Diff: {diff:+.6f}s")

def main():
    rclpy.init()
    node = ExactSyncChecker()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
