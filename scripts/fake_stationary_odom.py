#!/usr/bin/env python3
"""Publish a fake nav_msgs/Odometry indicating the robot is stationary.

Usage: source your install space, then:
  ROS_DOMAIN_ID=1 python3 scripts/fake_stationary_odom.py

This publishes a nav_msgs/Odometry with zero twist to /odom at 20 Hz.
MOLA's BridgeROS2 picks it up and forwards as CObservationOdometry to the
state estimator, which sets pose_already_updated_with_odom=true, preventing
twist-based pose extrapolation in estimated_navstate().
"""

import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
import math


class ZeroOdomPublisher(Node):
    def __init__(self):
        super().__init__("zero_odom_publisher")
        period = 1.0 / 20.0  # 20 Hz
        self.pub = self.create_publisher(Odometry, "/odom", 10)
        self.timer = self.create_timer(period, self.publish_zero_odom)
        self.get_logger().info("Publishing zero odometry on /odom at 20 Hz")

    def publish_zero_odom(self):
        msg = Odometry()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = "odom"
        msg.child_frame_id = "Trunk"
        msg.pose.pose.position.x = 0.0
        msg.pose.pose.position.y = 0.0
        msg.pose.pose.position.z = 0.0
        msg.pose.pose.orientation.x = 0.0
        msg.pose.pose.orientation.y = 0.0
        msg.pose.pose.orientation.z = 0.0
        msg.pose.pose.orientation.w = 1.0

        msg.twist.twist.linear.x = 0.0
        msg.twist.twist.linear.y = 0.0
        msg.twist.twist.linear.z = 0.0
        msg.twist.twist.angular.x = 0.0
        msg.twist.twist.angular.y = 0.0
        msg.twist.twist.angular.z = 0.0
        self.pub.publish(msg)


def main():
    rclpy.init()
    node = ZeroOdomPublisher()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
