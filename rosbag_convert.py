from rosbag2_py import StorageOptions, ConverterOptions, bag_rewrite
import yaml
import tempfile
import subprocess

def get_bag_start_time_ns(bag_path: str) -> int:
    """Extract the first message timestamp from a bag."""
    result = subprocess.run(
        ['ros2', 'bag', 'info', bag_path, '--yaml'],
        capture_output=True, text=True, check=True
    )
    info = yaml.safe_load(result.stdout)
    return info['starting_time']

def split_bag_with_api(bag_path: str, output_path: str, duration_sec: float, start_offset_sec: float = 0.0):
    start_time_ns = get_bag_start_time_ns(bag_path)
    start_ns = start_time_ns + int(start_offset_sec * 1e9)
    end_ns = start_ns + int(duration_sec * 1e9)

    config = {
        'output_bags': [{
            'uri': output_path,
            'all_topics': True,
            'all_services': True,
            'start_time_ns': start_ns,
            'end_time_ns': end_ns,
        }]
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        yaml.dump(config, f)
        config_file = f.name

    try:
        # Prepare input options for the bag.
        input_opts = [StorageOptions(uri=bag_path, storage_id='mcap')]  # Adjust 'mcap' if needed
        converter_opts = ConverterOptions(
            input_serialization_format='cdr',
            output_serialization_format='cdr'
        )
        bag_rewrite(input_opts, config_file, converter_opts)
        print(f"Successfully extracted {duration_sec} seconds to {output_path}")
    finally:
        import os
        os.unlink(config_file)

# Example usage
if __name__ == '__main__':
    split_bag_with_api('./maps/new_lidar', './maps/new_lidar_90s', 90.0)
