from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class CameraControls:
    # placeholder for future optional controls; intentionally minimal
    auto_exposure: bool = True
    laser_power: float | None = None
