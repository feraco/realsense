from __future__ import annotations

import base64

import cv2
import numpy as np


def depth_to_colormap_jpeg_data_url(depth_m: np.ndarray, *, max_width: int, z_min: float, z_max: float) -> str:
    depth = depth_m.copy()
    depth[(depth < z_min) | (depth > z_max)] = 0.0

    norm = np.zeros_like(depth, dtype=np.uint8)
    valid = depth > 0
    if np.any(valid):
        d = depth[valid]
        d = np.clip(d, z_min, z_max)
        d8 = (255.0 * (d - z_min) / max(1e-6, (z_max - z_min))).astype(np.uint8)
        norm[valid] = d8

    cm = cv2.applyColorMap(norm, cv2.COLORMAP_TURBO)

    h, w = cm.shape[:2]
    if w > max_width:
        scale = max_width / float(w)
        cm = cv2.resize(cm, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

    ok, enc = cv2.imencode(".jpg", cm, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
    if not ok:
        return ""
    b64 = base64.b64encode(enc.tobytes()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"