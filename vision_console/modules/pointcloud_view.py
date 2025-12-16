from __future__ import annotations

import base64

import cv2
import numpy as np


def render_point_cloud_to_jpeg_data_url(points_xyz: np.ndarray, *, width: int = 640, height: int = 480) -> str:
    """Render point cloud via Open3D OffscreenRenderer.

    Returns an empty string if Open3D rendering is unavailable (e.g., on macOS).
    """
    import sys
    
    # Open3D OffscreenRenderer doesn't work on macOS
    if sys.platform == "darwin":
        return ""

    try:
        import open3d as o3d  # type: ignore
        import open3d.visualization.rendering as rendering  # type: ignore
    except Exception:
        return ""

    if points_xyz.shape[0] < 50:
        return ""

    try:
        material = rendering.MaterialRecord()
        material.shader = "defaultUnlit"

        pcd = o3d.geometry.PointCloud()
        pcd.points = o3d.utility.Vector3dVector(points_xyz.astype(np.float64))

        renderer = rendering.OffscreenRenderer(width, height)
        scene = renderer.scene
        scene.set_background([0.07, 0.07, 0.07, 1.0])
        scene.add_geometry("pcd", pcd, material)

        bounds = pcd.get_axis_aligned_bounding_box()
        center = bounds.get_center()
        extent = bounds.get_extent()
        radius = float(np.linalg.norm(extent)) * 0.6 + 1e-6

        eye = center + np.array([0.0, 0.0, radius])
        up = np.array([0.0, -1.0, 0.0])
        scene.camera.look_at(center, eye, up)

        img = renderer.render_to_image()
        np_img = np.asarray(img)
        bgr = cv2.cvtColor(np_img, cv2.COLOR_RGBA2BGR)

        ok, enc = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        if not ok:
            return ""
        b64 = base64.b64encode(enc.tobytes()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}"
    except Exception:
        return ""