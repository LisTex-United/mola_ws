#!/usr/bin/env python3
"""
Relay node: listens to /tf for map->Trunk transforms and republishes
as amrl_msgs/Localization2DMsg on /localization.

This bridges MOLA's TF output to WebViz's expected localization input,
so the browser shows the robot's current pose on the map.
"""

import rclpy
from rclpy.node import Node
from tf2_ros import Buffer, TransformListener
from amrl_msgs.msg import Localization2DMsg, Pose2Df


class TfToLocalizationRelay(Node):
    def __init__(self):
        super().__init__("tf_to_localization_relay")

        self.declare_parameter("parent_frame", "map")
        self.declare_parameter("child_frame", "Trunk")
        self.declare_parameter("rate", 10.0)

        self.parent_frame = self.get_parameter("parent_frame").value
        self.child_frame = self.get_parameter("child_frame").value
        rate = self.get_parameter("rate").value

        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)

        self.pub = self.create_publisher(Localization2DMsg, "/localization", 10)

        self.timer = self.create_timer(1.0 / rate, self.timer_callback)

        self.get_logger().info(
            f"Relaying tf {self.parent_frame}->{self.child_frame} "
            f"to /localization at {rate} Hz"
        )

    def timer_callback(self):
        try:
            transform = self.tf_buffer.lookup_transform(
                self.parent_frame,
                self.child_frame,
                rclpy.time.Time(),
            )
        except Exception:
            # TF not available yet — skip this cycle
            return

        msg = Localization2DMsg()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.parent_frame
        msg.map = ""
        # yaw from quaternion
        q = transform.transform.rotation
        siny = 2.0 * (q.w * q.z + q.x * q.y)
        cosy = 1.0 - 2.0 * (q.y * q.y + q.z * q.z)
        yaw = math.atan2(siny, cosy)
        msg.pose = Pose2Df(
            x=transform.transform.translation.x,
            y=transform.transform.translation.y,
            theta=yaw,
        )
        self.pub.publish(msg)


def main():
    rclpy.init()
    node = TfToLocalizationRelay()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    import math
    main()
