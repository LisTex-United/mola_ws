#!/usr/bin/env python3
import argparse
import math
import numpy as np


def build_edges(occ_mask: np.ndarray):
    """
    From a binary occupancy mask, build per-cell boundary edges in grid vertex space.

    occ_mask[y, x] == True  -> occupied
    """
    h, w = occ_mask.shape

    # horizontal edges: between (vx, vy) and (vx+1, vy), vy in [0..h], vx in [0..w-1]
    h_edges = np.zeros((h + 1, w), dtype=bool)
    # vertical edges: between (vx, vy) and (vx, vy+1), vy in [0..h-1], vx in [0..w]
    v_edges = np.zeros((h, w + 1), dtype=bool)

    for y in range(h):
        for x in range(w):
            if not occ_mask[y, x]:
                continue

            # down neighbor (y-1)
            if y == 0 or not occ_mask[y - 1, x]:
                h_edges[y, x] = True

            # up neighbor (y+1)
            if y == h - 1 or not occ_mask[y + 1, x]:
                h_edges[y + 1, x] = True

            # left neighbor (x-1)
            if x == 0 or not occ_mask[y, x - 1]:
                v_edges[y, x] = True

            # right neighbor (x+1)
            if x == w - 1 or not occ_mask[y, x + 1]:
                v_edges[y, x + 1] = True

    return h_edges, v_edges


def merge_edges(h_edges: np.ndarray, v_edges: np.ndarray):
    """
    Merge contiguous horizontal and vertical edges into longer segments.

    Returns a list of segments in grid vertex coordinates:
      (vx1, vy1, vx2, vy2)
    """
    h = h_edges.shape[0] - 1
    w = h_edges.shape[1]
    segments = []

    # Horizontal: h_edges[vy, vx] is edge from (vx,vy) -> (vx+1,vy)
    for vy in range(h_edges.shape[0]):
        vx = 0
        while vx < w:
            if h_edges[vy, vx]:
                start_vx = vx
                while vx < w and h_edges[vy, vx]:
                    vx += 1
                end_vx = vx
                segments.append((start_vx, vy, end_vx, vy))
            else:
                vx += 1

    # Vertical: v_edges[vy, vx] is edge from (vx,vy) -> (vx,vy+1)
    for vx in range(v_edges.shape[1]):
        vy = 0
        while vy < v_edges.shape[0]:
            if v_edges[vy, vx]:
                start_vy = vy
                while vy < v_edges.shape[0] and v_edges[vy, vx]:
                    vy += 1
                end_vy = vy
                segments.append((vx, start_vy, vx, end_vy))
            else:
                vy += 1

    return segments


def grid_to_world(vx: float, vy: float, res: float, ox: float, oy: float, yaw: float):
    """
    Convert grid vertex (vx, vy) in cell units into world coords (meters).
    Cell (0,0) corner is at (ox,oy,yaw).
    """
    gx = vx * res
    gy = vy * res

    cos_y = math.cos(yaw)
    sin_y = math.sin(yaw)

    wx = ox + gx * cos_y - gy * sin_y
    wy = oy + gx * sin_y + gy * cos_y
    return wx, wy


def main():
    ap = argparse.ArgumentParser(
        description="Convert occupancy grid .npz (from save_gridmap_npz.py) "
                    "to AMRL .vectormap.txt"
    )
    ap.add_argument("npz_file", help="Input .npz gridmap file")
    ap.add_argument("output_txt", help="Output vectormap txt path")
    ap.add_argument(
        "--occ_threshold",
        type=float,
        default=0.5,
        help="P(occupied) >= this is considered occupied (default: 0.5)",
    )
    ap.add_argument(
        "--min_segment_length",
        type=float,
        default=0.1,
        help="Minimum segment length in meters (default: 0.2)",
    )
    args = ap.parse_args()

    data = np.load(args.npz_file, allow_pickle=True)

    occ = data["occupancy"]          # (H, W) float32, P(occupied) or nan
    res = float(data["resolution"])
    ox = float(data["origin_x"])
    oy = float(data["origin_y"])
    yaw = float(data["origin_yaw"])

    # Binary occupied mask
    occ_mask = np.zeros_like(occ, dtype=bool)
    valid = ~np.isnan(occ)
    occ_mask[valid] = occ[valid] >= args.occ_threshold

    h_edges, v_edges = build_edges(occ_mask)
    segments_grid = merge_edges(h_edges, v_edges)

    with open(args.output_txt, "w") as f:
        for vx1, vy1, vx2, vy2 in segments_grid:
            # Length in meters (grid units * resolution)
            length_cells = math.hypot(vx2 - vx1, vy2 - vy1)
            length_m = length_cells * res
            if length_m < args.min_segment_length:
                continue

            x1, y1 = grid_to_world(vx1, vy1, res, ox, oy, yaw)
            x2, y2 = grid_to_world(vx2, vy2, res, ox, oy, yaw)

            f.write(f"{x1: .6f}, {y1: .6f}, {x2: .6f}, {y2: .6f}\n")


if __name__ == "__main__":
    main()
