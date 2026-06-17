#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Imu

class ImuRestamper(Node):
    def __init__(self):
        super().__init__('imu_restamper')
        # Listen to the raw driver output
        self.sub = self.create_subscription(Imu, '/livox/imu', self.callback, 100)
        # Publish to a new corrected topic that MOLA will subscribe to
        self.pub = self.create_publisher(Imu, '/livox/imu_corrected', 100)

    def callback(self, msg):
        # Fix the Livox driver lie
        msg.header.frame_id = 'livox_imu_frame'
        self.pub.publish(msg)

def main():
    rclpy.init()
    rclpy.spin(ImuRestamper())
    rclpy.shutdown()

if __name__ == '__main__':
    main()
