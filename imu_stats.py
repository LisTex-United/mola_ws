import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Imu
import numpy as np
import time

class ImuStatsCalculator(Node):
    def __init__(self):
        super().__init__('imu_stats_calculator')
        
        # Subscribe to the Livox IMU topic
        self.subscription = self.create_subscription(
            Imu,
            '/livox/imu',
            self.listener_callback,
            10)
            
        self.start_time = None
        self.duration = 5.0 # Collect data for 5 seconds
        
        # Lists to store the data
        self.data_x = []
        self.data_y = []
        self.data_z = []
        
        self.get_logger().info('Listening to /livox/imu for 5 seconds...')

    def listener_callback(self, msg):
        if self.start_time is None:
            self.start_time = time.time()

        # Append the linear acceleration data
        self.data_x.append(msg.linear_acceleration.x)
        self.data_y.append(msg.linear_acceleration.y)
        self.data_z.append(msg.linear_acceleration.z)

        # Check if 5 seconds have passed
        if time.time() - self.start_time >= self.duration:
            self.calculate_and_print_stats()
            raise SystemExit # Gracefully exit the node

    def calculate_and_print_stats(self):
        # Calculate Means
        mean_x = np.mean(self.data_x)
        mean_y = np.mean(self.data_y)
        mean_z = np.mean(self.data_z)

        # Calculate Variances
        var_x = np.var(self.data_x)
        var_y = np.var(self.data_y)
        var_z = np.var(self.data_z)

        # Print the results
        self.get_logger().info('\n--- 5 Second IMU Statistics ---')
        self.get_logger().info(f'Total Samples Collected: {len(self.data_x)}')
        self.get_logger().info(f'X -> Mean: {mean_x:.6f} | Variance: {var_x:.6f}')
        self.get_logger().info(f'Y -> Mean: {mean_y:.6f} | Variance: {var_y:.6f}')
        self.get_logger().info(f'Z -> Mean: {mean_z:.6f} | Variance: {var_z:.6f}')

def main(args=None):
    rclpy.init(args=args)
    imu_stats_calculator = ImuStatsCalculator()
    
    try:
        rclpy.spin(imu_stats_calculator)
    except SystemExit:
        pass # Expected exit after 5 seconds
    finally:
        imu_stats_calculator.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

if __name__ == '__main__':
    main()