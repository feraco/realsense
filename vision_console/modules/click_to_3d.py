from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from vision_console.core.models import Click3DResult, FramePacket


def sample_depth_median(depth_m: np.ndarray, *, x: int, y: int, window: int) -> float | None:
    if window < 1 or window % 2 == 0:
        raise ValueError("window must be odd and >= 1")

    h, w = depth_m.shape[:2]
    if x < 0 or y < 0 or x >= w or y >= h:
        return None

    r = window // 2
    x0 = max(0, x - r)
    x1 = min(w, x + r + 1)
    y0 = max(0, y - r)
    y1 = min(h, y + r + 1)

    patch = depth_m[y0:y1, x0:x1]
    valid = patch[patch > 0]
    if valid.size == 0:
        return None
    return float(np.median(valid))


def deproject_pixel_to_point(*, x: float, y: float, z_m: float, fx: float, fy: float, cx: float, cy: float) -> Click3DResult:
    X = (x - cx) * z_m / fx
    Y = (y - cy) * z_m / fy
    return Click3DResult(x_m=float(X), y_m=float(Y), z_m=float(z_m))


@dataclass(slots=True)
class ClickTo3D:
    window: int = 5

    def compute(self, frame: FramePacket, *, x: int, y: int) -> Click3DResult | None:
        z = sample_depth_median(frame.depth_m, x=x, y=y, window=self.window)
        if z is None:
            return None
        intr = frame.intrinsics
        return deproject_pixel_to_point(x=x, y=y, z_m=z, fx=intr.fx, fy=intr.fy, cx=intr.cx, cy=intr.cy)
