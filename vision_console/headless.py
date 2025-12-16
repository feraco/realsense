from __future__ import annotations

import time
from pathlib import Path

import cv2
import numpy as np

from vision_console.config import AppConfig
from vision_console.core.logging import EventLog


def capture_headless(*, out_dir: Path, seconds: float, cfg: AppConfig | None = None) -> None:
    """Capture RGB + depth from RealSense without launching the UI.
    
    Saves frames as:
      {out_dir}/frame_{id:06d}_rgb.jpg
      {out_dir}/frame_{id:06d}_depth.png (uint16 millimeters)
    """
    try:
        import pyrealsense2 as rs  # type: ignore
    except ImportError:
        raise RuntimeError(
            "pyrealsense2 not installed. On Linux, run: poetry install --with realsense"
        ) from None

    if cfg is None:
        cfg = AppConfig()

    out_dir.mkdir(parents=True, exist_ok=True)
    event_log = EventLog()

    pipeline = rs.pipeline()
    config = rs.config()
    config.enable_stream(rs.stream.color, 848, 480, rs.format.bgr8, 30)
    config.enable_stream(rs.stream.depth, 848, 480, rs.format.z16, 30)

    align = rs.align(rs.stream.color)
    profile = pipeline.start(config)

    try:
        depth_sensor = profile.get_device().first_depth_sensor()
        depth_scale = float(depth_sensor.get_depth_scale())
    except Exception:
        depth_scale = 0.001

    event_log.append(f"Headless capture started: {out_dir} for {seconds}s")
    print(f"Capturing to {out_dir} for {seconds}s...")

    t0 = time.time()
    frame_id = 0

    try:
        while time.time() - t0 < seconds:
            frames = pipeline.wait_for_frames(timeout_ms=1000)
            frames = align.process(frames)

            color = frames.get_color_frame()
            depth = frames.get_depth_frame()
            if not color or not depth:
                continue

            rgb = np.asanyarray(color.get_data())
            depth_raw = np.asanyarray(depth.get_data())

            # Save RGB as JPEG
            rgb_path = out_dir / f"frame_{frame_id:06d}_rgb.jpg"
            cv2.imwrite(str(rgb_path), rgb, [int(cv2.IMWRITE_JPEG_QUALITY), 90])

            # Save depth as PNG (uint16 millimeters for lossless storage)
            depth_mm = (depth_raw.astype(np.float32) * (depth_scale * 1000.0)).astype(np.uint16)
            depth_path = out_dir / f"frame_{frame_id:06d}_depth.png"
            cv2.imwrite(str(depth_path), depth_mm)

            frame_id += 1
            if frame_id % 30 == 0:
                print(f"  {frame_id} frames captured...")

    finally:
        pipeline.stop()
        event_log.append(f"Headless capture finished: {frame_id} frames")
        print(f"Done: {frame_id} frames saved to {out_dir}")
