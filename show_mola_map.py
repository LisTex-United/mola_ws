#!/usr/bin/env python3
import argparse

import numpy as np
import matplotlib.pyplot as plt
from matplotlib import transforms, cm


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "npz_file",
        help="Path to gridmap .npz file saved by save_gridmap_npz.py",
    )
    args = parser.parse_args()

    data = np.load(args.npz_file, allow_pickle=True)

    occ = data["occupancy"]          # (H, W), floats in [0,1] or nan
    resolution = float(data["resolution"])
    origin_x = float(data["origin_x"])
    origin_y = float(data["origin_y"])
    origin_yaw = float(data["origin_yaw"])
    frame_id = str(data["frame_id"])

    print(f"Grid shape: {occ.shape} (H,W)")
    print(f"Resolution: {resolution} m/cell")
    print(f"Origin:     ({origin_x:.3f}, {origin_y:.3f}) m, yaw={origin_yaw:.3f} rad")
    print(f"Frame id:   {frame_id}")

    # For visualization: keep unknown cells (nan) as nan for special coloring
    occ_vis = occ.copy()

    fig, ax = plt.subplots(figsize=(6, 6))

    h, w = occ.shape
    width_m = w * resolution
    height_m = h * resolution

    # Create colormap: gray_r for 0.0-1.0, blue for NaN
    cmap = cm.gray_r.copy()
    cmap.set_bad('blue')  # NaN values will be blue

    # Place the grid in local map coordinates before rotating/translating.
    im = ax.imshow(
        occ_vis,
        origin="lower",
        extent=(0.0, width_m, 0.0, height_m),
        cmap=cmap,
        vmin=0.0,
        vmax=1.0,
    )

    # Rotate + translate map into world frame so axes are actual meters.
    grid_to_world = (
        transforms.Affine2D()
        .rotate(origin_yaw)
        .translate(origin_x, origin_y)
    )
    im.set_transform(grid_to_world + ax.transData)

    # Compute world-space bounds to set tight axis limits.
    corners = np.array(
        [
            [0.0, 0.0],
            [width_m, 0.0],
            [width_m, height_m],
            [0.0, height_m],
        ]
    )
    rot = grid_to_world.transform(corners)
    pad = 0.05 * max(width_m, height_m)
    ax.set_xlim(rot[:, 0].min() - pad, rot[:, 0].max() + pad)
    ax.set_ylim(rot[:, 1].min() - pad, rot[:, 1].max() + pad)

    ax.set_xlabel("x [m]")
    ax.set_ylabel("y [m]")
    ax.set_aspect("equal", adjustable="box")
    ax.set_title("2D Occupancy Grid (world frame)")

    ax.axhline(0.0, color="k", linewidth=0.5)
    ax.axvline(0.0, color="k", linewidth=0.5)

    fig.colorbar(im, ax=ax, label="P(occupied)")
    fig.tight_layout()
    plt.show()


if __name__ == "__main__":
    main()
