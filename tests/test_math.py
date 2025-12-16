from __future__ import annotations

import numpy as np

from vision_console.config import AppConfig, load_config, save_config
from vision_console.modules.click_to_3d import deproject_pixel_to_point, sample_depth_median


def test_deproject_known() -> None:
    # Simple pinhole: center pixel should map to X=Y=0
    fx, fy, cx, cy = 100.0, 100.0, 2.0, 2.0
    z = 2.0
    r0 = deproject_pixel_to_point(x=cx, y=cy, z_m=z, fx=fx, fy=fy, cx=cx, cy=cy)
    assert np.isclose(r0.x_m, 0.0)
    assert np.isclose(r0.y_m, 0.0)
    assert np.isclose(r0.z_m, z)

    # One pixel to the right -> X = (1)*Z/fx
    r1 = deproject_pixel_to_point(x=cx + 1.0, y=cy, z_m=z, fx=fx, fy=fy, cx=cx, cy=cy)
    assert np.isclose(r1.x_m, z / fx)


def test_sample_depth_median_window() -> None:
    depth = np.zeros((5, 5), dtype=np.float32)
    depth[2, 2] = 1.0
    depth[2, 3] = 2.0
    depth[3, 2] = 3.0

    z = sample_depth_median(depth, x=2, y=2, window=5)
    assert z is not None
    assert np.isclose(z, 2.0)

    z2 = sample_depth_median(depth, x=0, y=0, window=3)
    assert z2 is None


def test_config_roundtrip(tmp_path) -> None:
    p = tmp_path / "cfg.json"
    cfg = AppConfig(rgb_max_width=777, click_window=7)
    save_config(p, cfg)
    loaded = load_config(p)
    assert loaded.rgb_max_width == 777
    assert loaded.click_window == 7
