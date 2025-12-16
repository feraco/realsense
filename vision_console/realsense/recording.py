from __future__ import annotations

import json
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from vision_console.core.models import Intrinsics


@dataclass(slots=True)
class NativeRecordingHeader:
    version: int
    created_s: float
    rgb_format: str


def record_cli(*, out: Path, seconds: float) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    suffix = out.suffix.lower()

    if suffix == ".bag":
        try:
            _record_bag(out=out, seconds=seconds)
            return
        except Exception as e:
            print(f".bag recording failed ({e}); falling back to native .vcr")
            out = out.with_suffix(".vcr")

    _record_native(out=out, seconds=seconds)


def replay_cli(*, file: Path) -> None:
    from vision_console.main import run_dashboard

    if file.suffix.lower() == ".bag":
        run_dashboard(replay_path=str(file))
        return

    # native replay uses a synthetic capture path
    run_dashboard(replay_path=str(file))


def _record_bag(*, out: Path, seconds: float) -> None:
    import pyrealsense2 as rs  # type: ignore

    pipeline = rs.pipeline()
    config = rs.config()
    config.enable_record_to_file(str(out))

    # common defaults
    config.enable_stream(rs.stream.color, 848, 480, rs.format.bgr8, 30)
    config.enable_stream(rs.stream.depth, 848, 480, rs.format.z16, 30)

    pipeline.start(config)
    t0 = time.time()
    try:
        while time.time() - t0 < seconds:
            pipeline.wait_for_frames()
    finally:
        pipeline.stop()


def _record_native(*, out: Path, seconds: float) -> None:
    import pyrealsense2 as rs  # type: ignore

    pipeline = rs.pipeline()
    config = rs.config()
    config.enable_stream(rs.stream.color, 848, 480, rs.format.bgr8, 30)
    config.enable_stream(rs.stream.depth, 848, 480, rs.format.z16, 30)

    align = rs.align(rs.stream.color)
    profile = pipeline.start(config)

    header = NativeRecordingHeader(version=1, created_s=time.time(), rgb_format="BGR")

    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("header.json", json.dumps(header.__dict__, indent=2))

        t0 = time.time()
        i = 0
        try:
            while time.time() - t0 < seconds:
                frames = pipeline.wait_for_frames()
                frames = align.process(frames)

                color = frames.get_color_frame()
                depth = frames.get_depth_frame()
                if not color or not depth:
                    continue

                rgb = np.asanyarray(color.get_data())
                depth_raw = np.asanyarray(depth.get_data()).astype(np.float32)

                depth_scale = 0.001
                try:
                    depth_sensor = profile.get_device().first_depth_sensor()
                    depth_scale = float(depth_sensor.get_depth_scale())
                except Exception:
                    pass

                depth_m = depth_raw * depth_scale

                intr = depth.profile.as_video_stream_profile().intrinsics
                intrinsics = Intrinsics(
                    fx=float(intr.fx),
                    fy=float(intr.fy),
                    cx=float(intr.ppx),
                    cy=float(intr.ppy),
                    width=int(intr.width),
                    height=int(intr.height),
                )

                ts = time.time()

                ok, jpg = cv2.imencode(".jpg", rgb, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
                if not ok:
                    continue

                zf.writestr(f"frames/{i:06d}.rgb.jpg", jpg.tobytes())
                zf.writestr(f"frames/{i:06d}.depth.npy", depth_m.astype(np.float32).tobytes())
                zf.writestr(f"frames/{i:06d}.meta.json", json.dumps({"t": ts, "intr": intrinsics.__dict__}))
                i += 1
        finally:
            pipeline.stop()


class NativeReplay:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._zf = zipfile.ZipFile(path, "r")
        self._frames = sorted({n.split("/")[-1].split(".")[0] for n in self._zf.namelist() if n.startswith("frames/")})
        self._idx = 0

    def close(self) -> None:
        self._zf.close()

    def next(self) -> tuple[np.ndarray, np.ndarray, float, Intrinsics] | None:
        if self._idx >= len(self._frames):
            return None
        key = self._frames[self._idx]
        self._idx += 1

        meta = json.loads(self._zf.read(f"frames/{key}.meta.json").decode("utf-8"))
        intr = Intrinsics(**meta["intr"])
        ts = float(meta["t"])

        rgb_jpg = np.frombuffer(self._zf.read(f"frames/{key}.rgb.jpg"), dtype=np.uint8)
        rgb = cv2.imdecode(rgb_jpg, cv2.IMREAD_COLOR)

        depth_bytes = self._zf.read(f"frames/{key}.depth.npy")
        depth_m = np.frombuffer(depth_bytes, dtype=np.float32).reshape((intr.height, intr.width))

        return rgb, depth_m, ts, intr
