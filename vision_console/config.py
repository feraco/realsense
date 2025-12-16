from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

import json


@dataclass(slots=True)
class AppConfig:
    # Image sizes to stream/render in UI
    rgb_max_width: int = 848

    # Depth sampling
    click_window: int = 5

    # Floor/obstacle
    floor_voxel_size_m: float = 0.02
    floor_ransac_n: int = 3
    floor_ransac_distance_threshold_m: float = 0.02
    floor_num_iterations: int = 200
    up_axis: tuple[float, float, float] = (0.0, -1.0, 0.0)  # RealSense camera coords: +y is down

    obstacle_height_threshold_m: float = 0.10
    obstacle_z_min_m: float = 0.2
    obstacle_z_max_m: float = 3.0

    # Diagnostics
    frame_timeout_s: float = 1.0


def load_config(path: str | Path) -> AppConfig:
    p = Path(path)
    if not p.exists():
        return AppConfig()
    data = json.loads(p.read_text(encoding="utf-8"))
    return AppConfig(**data)


def save_config(path: str | Path, cfg: AppConfig) -> None:
    p = Path(path)
    p.write_text(json.dumps(asdict(cfg), indent=2, sort_keys=True), encoding="utf-8")


def update_config(cfg: AppConfig, **kwargs: Any) -> AppConfig:
    data = asdict(cfg)
    data.update(kwargs)
    return AppConfig(**data)
