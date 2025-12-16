from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from vision_console.core.models import FramePacket, ObstacleMetrics, PlaneModel


@dataclass(slots=True)
class FloorObstacleConfig:
    voxel_size_m: float = 0.02
    ransac_n: int = 3
    distance_threshold_m: float = 0.02
    num_iterations: int = 200
    up_axis: tuple[float, float, float] = (0.0, -1.0, 0.0)

    obstacle_height_threshold_m: float = 0.10
    obstacle_z_min_m: float = 0.2
    obstacle_z_max_m: float = 3.0


def _to_points(frame: FramePacket, *, stride: int = 2) -> np.ndarray:
    intr = frame.intrinsics
    depth = frame.depth_m[::stride, ::stride]
    h, w = depth.shape

    ys, xs = np.mgrid[0:h, 0:w]
    xs = xs.astype(np.float32) * stride
    ys = ys.astype(np.float32) * stride

    z = depth.astype(np.float32)
    valid = z > 0
    if not np.any(valid):
        return np.zeros((0, 3), dtype=np.float32)

    x = (xs - intr.cx) * z / intr.fx
    y = (ys - intr.cy) * z / intr.fy

    pts = np.stack([x, y, z], axis=-1)
    return pts[valid]


def fit_floor_plane_open3d(points: np.ndarray, cfg: FloorObstacleConfig) -> PlaneModel | None:
    import sys
    
    # Open3D can be unstable on macOS
    if sys.platform == "darwin":
        return None
    
    try:
        import open3d as o3d  # type: ignore
    except Exception:
        return None

    if points.shape[0] < 200:
        return None

    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(points.astype(np.float64))

    if cfg.voxel_size_m > 0:
        pcd = pcd.voxel_down_sample(cfg.voxel_size_m)

    if len(pcd.points) < 200:
        return None

    model, inliers = pcd.segment_plane(
        distance_threshold=cfg.distance_threshold_m,
        ransac_n=cfg.ransac_n,
        num_iterations=cfg.num_iterations,
    )
    a, b, c, d = (float(model[0]), float(model[1]), float(model[2]), float(model[3]))

    n = np.array([a, b, c], dtype=np.float32)
    nn = float(np.linalg.norm(n))
    if nn <= 1e-6:
        return None
    n = n / nn
    a, b, c = float(n[0]), float(n[1]), float(n[2])
    d = float(d) / nn

    up = np.array(cfg.up_axis, dtype=np.float32)
    upn = float(np.linalg.norm(up))
    if upn > 0:
        up = up / upn
        if float(n.dot(up)) < 0:
            a, b, c, d = -a, -b, -c, -d

    return PlaneModel(a=a, b=b, c=c, d=d)


def obstacle_mask_and_metrics(frame: FramePacket, plane: PlaneModel, cfg: FloorObstacleConfig) -> tuple[np.ndarray, ObstacleMetrics]:
    intr = frame.intrinsics
    pts = _to_points(frame, stride=3)

    if pts.shape[0] == 0:
        mask = np.zeros((intr.height, intr.width), dtype=np.uint8)
        return mask, ObstacleMetrics(obstacle_points=0, min_distance_m=None)

    n = np.array([plane.a, plane.b, plane.c], dtype=np.float32)
    d = float(plane.d)

    # Signed distance along plane normal
    heights = pts @ n + d

    z = pts[:, 2]
    roi = (z >= cfg.obstacle_z_min_m) & (z <= cfg.obstacle_z_max_m)
    obs = roi & (heights > cfg.obstacle_height_threshold_m)

    obs_pts = pts[obs]

    mask = np.zeros((intr.height, intr.width), dtype=np.uint8)
    min_dist = None

    if obs_pts.shape[0] > 0:
        # project back to image
        xs = (obs_pts[:, 0] * intr.fx / obs_pts[:, 2] + intr.cx).astype(np.int32)
        ys = (obs_pts[:, 1] * intr.fy / obs_pts[:, 2] + intr.cy).astype(np.int32)
        valid = (xs >= 0) & (xs < intr.width) & (ys >= 0) & (ys < intr.height)
        xs = xs[valid]
        ys = ys[valid]
        mask[ys, xs] = 255
        min_dist = float(np.min(obs_pts[:, 2]))

    metrics = ObstacleMetrics(obstacle_points=int(obs_pts.shape[0]), min_distance_m=min_dist)
    return mask, metrics
