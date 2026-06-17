#!/usr/bin/env python3

import argparse
import math
import time

import rclpy
from rclpy.node import Node
from tf2_ros import Buffer, TransformListener, TransformException


def quaternion_to_rpy(qx, qy, qz, qw):
    # Standard ROS quaternion to roll/pitch/yaw conversion.
    # See: https://en.wikipedia.org/wiki/Conversion_between_quaternions_and_Euler_angles
    sinr_cosp = 2.0 * (qw * qx + qy * qz)
    cosr_cosp = 1.0 - 2.0 * (qx * qx + qy * qy)
    roll = math.atan2(sinr_cosp, cosr_cosp)

    sinp = 2.0 * (qw * qy - qz * qx)
    if abs(sinp) >= 1.0:
        pitch = math.copysign(math.pi / 2.0, sinp)
    else:
        pitch = math.asin(sinp)

    siny_cosp = 2.0 * (qw * qz + qx * qy)
    cosy_cosp = 1.0 - 2.0 * (qy * qy + qz * qz)
    yaw = math.atan2(siny_cosp, cosy_cosp)

    return roll, pitch, yaw


def finalize_stats(count, sum_vals, sum_sq_vals):
    if count == 0:
        return [float("nan")] * len(sum_vals), [float("nan")] * len(sum_vals)
    mean = [s / count for s in sum_vals]
    var = [(ss / count) - (m * m) for ss, m in zip(sum_sq_vals, mean)]
    return mean, var


class TfStatsNode(Node):
    def __init__(self, parent_frame, child_frame, duration_s, rate_hz):
        super().__init__("observe_tf_stats")
        self.parent_frame = parent_frame
        self.child_frame = child_frame
        self.duration_s = duration_s
        self.rate_hz = rate_hz

        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)

        # Translation stats: x, y, z
        self.t_sum = [0.0, 0.0, 0.0]
        self.t_sum_sq = [0.0, 0.0, 0.0]
        # Rotation stats: roll, pitch, yaw
        self.r_sum = [0.0, 0.0, 0.0]
        self.r_sum_sq = [0.0, 0.0, 0.0]
        self.count = 0

    def sample_once(self):
        try:
            tf = self.tf_buffer.lookup_transform(
                self.parent_frame,
                self.child_frame,
                rclpy.time.Time(),
            )
        except TransformException as exc:
            self.get_logger().warn(f"TF lookup failed: {exc}")
            return

        t = tf.transform.translation
        q = tf.transform.rotation

        self.t_sum[0] += t.x
        self.t_sum[1] += t.y
        self.t_sum[2] += t.z

        self.t_sum_sq[0] += t.x * t.x
        self.t_sum_sq[1] += t.y * t.y
        self.t_sum_sq[2] += t.z * t.z

        roll, pitch, yaw = quaternion_to_rpy(q.x, q.y, q.z, q.w)
        r_vals = [roll, pitch, yaw]
        for i, v in enumerate(r_vals):
            self.r_sum[i] += v
            self.r_sum_sq[i] += v * v

        self.count += 1

    def run(self):
        start = time.time()
        period = 1.0 / self.rate_hz if self.rate_hz > 0 else 0.1
        while rclpy.ok() and (time.time() - start) < self.duration_s:
            rclpy.spin_once(self, timeout_sec=0.1)
            self.sample_once()
            time.sleep(period)

        t_mean, t_var = finalize_stats(self.count, self.t_sum, self.t_sum_sq)
        r_mean, r_var = finalize_stats(self.count, self.r_sum, self.r_sum_sq)

        self.get_logger().info(
            f"Samples: {self.count}\n"
            f"Translation mean (x,y,z): {t_mean}\n"
            f"Translation variance (x,y,z): {t_var}\n"
            f"Rotation mean (roll,pitch,yaw rad): {r_mean}\n"
            f"Rotation variance (roll,pitch,yaw rad): {r_var}"
        )


def main():
    parser = argparse.ArgumentParser(description="Observe TF stats over a fixed duration.")
    parser.add_argument("--parent", default="map", help="Parent frame (default: map)")
    parser.add_argument("--child", default="Trunk", help="Child frame (default: Trunk)")
    parser.add_argument("--duration", type=float, default=60.0, help="Duration in seconds")
    parser.add_argument("--rate", type=float, default=10.0, help="Sample rate in Hz")
    args = parser.parse_args()

    rclpy.init()
    node = TfStatsNode(args.parent, args.child, args.duration, args.rate)
    try:
        node.run()
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
