from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

from vision_console.core.models import FramePacket, Intrinsics


@dataclass(slots=True)
class SimConfig:
    width: int = 848
    height: int = 480
    fps: float = 30.0

    fx: float = 615.0
    fy: float = 615.0
    cx: float = 424.0
    cy: float = 240.0


class SimulatedSource:
    """Synthetic RGB + aligned depth (meters) generator.

    Produces:
    - RGB: moving gradients + a rectangle
    - Depth: a sloped plane with a moving "obstacle" bump

    Depth is always > 0 in most pixels to exercise click-to-3D.
    """

    def __init__(self, cfg: SimConfig | None = None) -> None:
        self.cfg = cfg or SimConfig()
        self._frame_id = 0
        self._t0 = time.time()

        self.intrinsics = Intrinsics(
            fx=self.cfg.fx,
            fy=self.cfg.fy,
            cx=self.cfg.cx,
            cy=self.cfg.cy,
            width=self.cfg.width,
            height=self.cfg.height,
        )

    def next(self) -> FramePacket:
        self._frame_id += 1
        t = time.time() - self._t0

        h, w = self.cfg.height, self.cfg.width
        xs = np.linspace(0, 1, w, dtype=np.float32)[None, :]
        ys = np.linspace(0, 1, h, dtype=np.float32)[:, None]

        # Depth plane in meters: ~0.6 to ~3.0
        depth = 0.8 + 1.8 * xs + 0.3 * np.sin(2 * np.pi * (ys + 0.15 * t))

        # Add an obstacle bump moving left/right
        cx = int((0.5 + 0.35 * np.sin(0.7 * t)) * (w - 1))
        cy = int((0.55 + 0.20 * np.cos(0.6 * t)) * (h - 1))
        rr = 28
        yy, xx = np.ogrid[:h, :w]
        mask = (xx - cx) ** 2 + (yy - cy) ** 2 <= rr**2
        depth = depth.astype(np.float32)
        depth[mask] = np.maximum(0.25, depth[mask] - 0.35)

        # Add sparse invalid pixels
        invalid = (np.mod((xx + 7 * yy + self._frame_id), 97) == 0)
        depth[invalid] = 0.0

        # RGB (BGR) gradient + rectangle marker
        b = (255.0 * xs).repeat(h, axis=0)
        g = (255.0 * ys).repeat(w, axis=1)
        r = (255.0 * (0.5 + 0.5 * np.sin(2 * np.pi * (xs + 0.2 * t)))).repeat(h, axis=0)

        rgb = np.stack([b, g, r], axis=-1).astype(np.uint8)
        x0, y0 = max(0, cx - 40), max(0, cy - 25)
        x1, y1 = min(w, cx + 40), min(h, cy + 25)
        rgb[y0:y1, x0:x1, :] = np.array([40, 40, 255], dtype=np.uint8)

        now = time.time()
        return FramePacket(
            rgb=rgb,
            depth_m=depth,
            timestamp_s=now,
            frame_id=self._frame_id,
            intrinsics=self.intrinsics,
            device_serial="SIM",
        )

    def sleep_to_rate(self, start_t: float) -> None:
        if self.cfg.fps <= 0:
            return
        period = 1.0 / self.cfg.fps
        dt = time.time() - start_t
        if dt < period:
            time.sleep(period - dt)
