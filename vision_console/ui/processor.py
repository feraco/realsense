from __future__ import annotations

from dataclasses import dataclass
from threading import Event, Lock, Thread

import numpy as np

from vision_console.config import AppConfig
from vision_console.core.bus import FrameBus
from vision_console.core.logging import EventLog
from vision_console.core.models import FramePacket
from vision_console.modules.floor_obstacle import FloorObstacleConfig, fit_floor_plane_open3d, obstacle_mask_and_metrics
from vision_console.modules.pointcloud_view import render_point_cloud_to_jpeg_data_url


@dataclass(slots=True)
class ProcessedOutputs:
    # Results are optional; UI should fall back gracefully.
    obstacle_mask: np.ndarray | None = None
    obstacle_points: int = 0
    obstacle_min_z_m: float | None = None

    pointcloud_image_url: str = ""


class FrameProcessor:
    """Background processing so the NiceGUI thread stays responsive."""

    def __init__(
        self,
        *,
        frame_bus: FrameBus[FramePacket],
        cfg: AppConfig,
        event_log: EventLog,
    ) -> None:
        self._frame_bus = frame_bus
        self._cfg = cfg
        self._event_log = event_log

        self._stop = Event()
        self._thread: Thread | None = None

        self._lock = Lock()
        self._enabled_floor = True
        self._enabled_pc = True
        self._zmin = cfg.obstacle_z_min_m
        self._zmax = cfg.obstacle_z_max_m
        self._hth = cfg.obstacle_height_threshold_m

        self._out = ProcessedOutputs()
        self._last_frame_id = -1

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = Thread(target=self._loop, name="frame-processor", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)

    def set_enabled(self, *, floor: bool, pointcloud: bool) -> None:
        with self._lock:
            self._enabled_floor = floor
            self._enabled_pc = pointcloud

    def set_thresholds(self, *, zmin: float, zmax: float, obstacle_height_m: float) -> None:
        with self._lock:
            self._zmin = zmin
            self._zmax = zmax
            self._hth = obstacle_height_m

    def outputs(self) -> ProcessedOutputs:
        with self._lock:
            return ProcessedOutputs(
                obstacle_mask=self._out.obstacle_mask,
                obstacle_points=self._out.obstacle_points,
                obstacle_min_z_m=self._out.obstacle_min_z_m,
                pointcloud_image_url=self._out.pointcloud_image_url,
            )

    def _loop(self) -> None:
        while not self._stop.is_set():
            frame = self._frame_bus.latest()
            if frame is None or frame.frame_id == self._last_frame_id:
                self._stop.wait(0.02)
                continue

            self._last_frame_id = frame.frame_id

            with self._lock:
                enabled_floor = self._enabled_floor
                enabled_pc = self._enabled_pc
                zmin = self._zmin
                zmax = self._zmax
                hth = self._hth

            out = ProcessedOutputs()

            if enabled_floor:
                try:
                    floor_cfg = FloorObstacleConfig(
                        voxel_size_m=self._cfg.floor_voxel_size_m,
                        ransac_n=self._cfg.floor_ransac_n,
                        distance_threshold_m=self._cfg.floor_ransac_distance_threshold_m,
                        num_iterations=self._cfg.floor_num_iterations,
                        up_axis=self._cfg.up_axis,
                        obstacle_height_threshold_m=hth,
                        obstacle_z_min_m=zmin,
                        obstacle_z_max_m=zmax,
                    )

                    pts = _to_points(frame, stride=3)
                    plane = fit_floor_plane_open3d(pts, floor_cfg)
                    if plane is not None:
                        mask, metrics = obstacle_mask_and_metrics(frame, plane, floor_cfg)
                        out.obstacle_mask = mask
                        out.obstacle_points = metrics.obstacle_points
                        out.obstacle_min_z_m = metrics.min_distance_m
                except Exception as e:
                    # Open3D can fail on macOS
                    self._event_log.append(f"Floor detection error: {e}")
                    out.obstacle_mask = None

            if enabled_pc:
                try:
                    pts = _to_points(frame, stride=2)
                    # downsample to keep rendering reasonable
                    if pts.shape[0] > 20000:
                        idx = np.random.choice(pts.shape[0], 20000, replace=False)
                        pts = pts[idx]
                    out.pointcloud_image_url = render_point_cloud_to_jpeg_data_url(pts)
                except Exception as e:
                    # Open3D offscreen rendering can fail on macOS
                    self._event_log.append(f"Point cloud render error: {e}")
                    out.pointcloud_image_url = ""

            with self._lock:
                self._out = out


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
