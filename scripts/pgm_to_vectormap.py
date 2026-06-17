#!/usr/bin/env python3
"""
Convert a PGM+YAML occupancy grid map to WebViz's vectormap.json format.

Usage (inside container):
    python3 scripts/pgm_to_vectormap.py maps/my_map_new_lidar.yaml -o src/webviz/maps/my_map.vectormap.json
"""

import argparse
import json
import struct
import sys
from pathlib import Path

import cv2
import numpy as np
import yaml


def read_pgm_yaml(yaml_path):
    yaml_path = Path(yaml_path)
    meta = yaml.safe_load(yaml_path.read_text())

    pgm_path = yaml_path.parent / meta["image"]
    if not pgm_path.exists():
        raise FileNotFoundError(f"PGM not found: {pgm_path}")

    with open(pgm_path, "rb") as f:
        # Read PGM header
        magic = f.readline().strip()
        if magic not in (b"P5", b"P2"):
            raise ValueError(f"Unsupported PGM format: {magic}")

        # Skip comments
        line = f.readline()
        while line.startswith(b"#"):
            line = f.readline()

        width, height = map(int, line.split())
        maxval = int(f.readline().strip())

        data = np.frombuffer(f.read(), dtype=np.uint8 if maxval < 256 else np.uint16)
        img = data.reshape((height, width))

    if meta.get("negate", 0):
        img = 255 - img

    return img, meta


def extract_walls(img, meta):
    height, width = img.shape
    resolution = meta["resolution"]  # m/pixel
    origin_x, origin_y, _ = meta["origin"]

    # Occupied: pixel value < occupied_thresh * maxval (or close to 0)
    occupied_thresh = int(meta.get("occupied_thresh", 0.65) * 255)

    # Binary: 255 = occupied, 0 = free
    _, occupied = cv2.threshold(img, occupied_thresh, 255, cv2.THRESH_BINARY_INV)

    # Find contours of occupied regions
    contours, _ = cv2.findContours(occupied, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_TC89_KCOS)

    segments = []
    for contour in contours:
        if len(contour) < 2:
            continue
        # Approximate contour to polygon with epsilon = 2 pixels (conservative)
        epsilon = 2.0
        approx = cv2.approxPolyDP(contour, epsilon, closed=True).squeeze()

        if approx.ndim != 2 or len(approx) < 2:
            continue

        # Each edge of the polygon becomes a line segment
        for i in range(len(approx)):
            p0_px = approx[i]
            p1_px = approx[(i + 1) % len(approx)]

            # Pixel → world coordinates
            # PGM origin is at bottom-left; pixel (0,0) is top-left
            p0_x = origin_x + p0_px[0] * resolution
            p0_y = origin_y + (height - p0_px[1]) * resolution
            p1_x = origin_x + p1_px[0] * resolution
            p1_y = origin_y + (height - p1_px[1]) * resolution

            # Skip tiny segments (< 1 cm)
            dx, dy = p1_x - p0_x, p1_y - p0_y
            if np.hypot(dx, dy) < 0.01:
                continue

            segments.append({
                "p0": {"x": round(p0_x, 6), "y": round(p0_y, 6)},
                "p1": {"x": round(p1_x, 6), "y": round(p1_y, 6)},
            })

    return segments


def main():
    parser = argparse.ArgumentParser(description="PGM+YAML → WebViz vectormap.json")
    parser.add_argument("yaml_path", help="Path to the .yaml file")
    parser.add_argument("-o", "--output", required=True, help="Output vectormap.json path")
    parser.add_argument(
        "-e", "--epsilon", type=float, default=2.0,
        help="Polygon approximation epsilon in pixels (default: 2.0)"
    )
    args = parser.parse_args()

    print(f"Loading {args.yaml_path} ...")
    img, meta = read_pgm_yaml(args.yaml_path)

    print(f"Image: {img.shape[1]}x{img.shape[0]}, "
          f"res={meta['resolution']:.3f} m/px, "
          f"origin=({meta['origin'][0]:.1f}, {meta['origin'][1]:.1f})")

    print("Extracting walls ...")
    segments = extract_walls(img, meta)

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(segments, indent=2))
    print(f"Wrote {len(segments)} line segments to {output}")


if __name__ == "__main__":
    main()
