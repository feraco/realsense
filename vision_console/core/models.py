from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np


@dataclass(frozen=True, slots=True)
class Intrinsics:
    fx: float
    fy: float
    cx: float
    cy: float
    width: int
    height: int


RgbFormat = Literal["BGR"]


@dataclass(frozen=True, slots=True)
class FramePacket:
    """A single RGB + aligned depth frame.

    Conventions:
    - `rgb` is BGR uint8 (OpenCV convention).
    - `depth_m` is float32 meters, aligned to `rgb`.
    """

    rgb: np.ndarray
    depth_m: np.ndarray
    timestamp_s: float
    frame_id: int
    intrinsics: Intrinsics
    device_serial: str | None = None
    rgb_format: RgbFormat = "BGR"


@dataclass(frozen=True, slots=True)
class PlaneModel:
    # Plane equation: ax + by + cz + d = 0 (a,b,c normalized)
    a: float
    b: float
    c: float
    d: float


@dataclass(frozen=True, slots=True)
class Click3DResult:
    x_m: float
    y_m: float
    z_m: float


@dataclass(frozen=True, slots=True)
class ObstacleMetrics:
    obstacle_points: int
    min_distance_m: float | None
