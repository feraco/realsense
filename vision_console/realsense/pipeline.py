from __future__ import annotations

import time
from dataclasses import dataclass, replace
from enum import Enum
from pathlib import Path
from threading import Event, Lock, Thread

import numpy as np

from vision_console.config import AppConfig
from vision_console.core.bus import FrameBus
from vision_console.core.logging import EventLog
from vision_console.core.models import FramePacket, Intrinsics


class CameraState(str, Enum):
    DISCONNECTED = "DISCONNECTED"
    RECONNECTING = "RECONNECTING"
    CONNECTED = "CONNECTED"


@dataclass(slots=True)
class CaptureStats:
    fps: float = 0.0
    latency_ms: float = 0.0
    depth_valid_pct: float = 0.0
    dropped_frames: int = 0
    state: CameraState = CameraState.DISCONNECTED


class CaptureController:
    def __init__(
        self,
        *,
        frame_bus: FrameBus[FramePacket],
        event_log: EventLog,
        cfg: AppConfig,
        replay_path: str | None = None,
    ) -> None:
        self._frame_bus = frame_bus
        self._event_log = event_log
        self._cfg = cfg
        self._replay_path = replay_path

        self._stats = CaptureStats()
        self._stats_lock = Lock()

        self._stop = Event()
        self._thread: Thread | None = None

        self._device_serial: str | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = Thread(target=self._run_loop, name="realsense-capture", daemon=True)
        self._thread.start()

    def switch_source(self, replay_path: str | None) -> None:
        """Switch between live camera (None) and replay sources (.bag/.vcr)."""

        self.stop()
        self._replay_path = replay_path
        self.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)

    def stats(self) -> CaptureStats:
        with self._stats_lock:
            return replace(self._stats)

    def _set_state(self, state: CameraState) -> None:
        with self._stats_lock:
            self._stats.state = state

    def _update_metrics(self, *, fps: float, latency_ms: float, depth_valid_pct: float) -> None:
        with self._stats_lock:
            self._stats.fps = fps
            self._stats.latency_ms = latency_ms
            self._stats.depth_valid_pct = depth_valid_pct
            self._stats.dropped_frames = self._frame_bus.dropped_total

    def _run_loop(self) -> None:
        # Import pyrealsense2 only inside the capture thread so the UI can run without it.
        replay_str = str(self._replay_path) if self._replay_path else ""
        is_sim = replay_str.lower() in {"sim", "__sim__"}
        is_native_replay = bool(self._replay_path) and replay_str.lower().endswith(".vcr")

        if is_sim:
            from vision_console.sim.source import SimulatedSource

            self._set_state(CameraState.CONNECTED)
            self._event_log.append("Simulated camera started")
            sim = SimulatedSource()
            frame_id = 0
            t0 = time.time()
            try:
                while not self._stop.is_set():
                    loop_t = time.time()
                    pkt = sim.next()
                    frame_id = pkt.frame_id
                    self._frame_bus.publish(pkt)

                    valid = float(np.count_nonzero(pkt.depth_m > 0))
                    total = float(pkt.depth_m.size)
                    depth_valid_pct = 100.0 * valid / total if total > 0 else 0.0
                    fps = frame_id / max(1e-6, (time.time() - t0))
                    self._update_metrics(fps=fps, latency_ms=0.0, depth_valid_pct=depth_valid_pct)

                    sim.sleep_to_rate(loop_t)
            finally:
                self._event_log.append("Simulated camera stopped")
                self._set_state(CameraState.DISCONNECTED)
            return
        if is_native_replay:
            from vision_console.realsense.recording import NativeReplay

            self._set_state(CameraState.CONNECTED)
            self._event_log.append(f"Replay (native) started: {self._replay_path}")
            rep = NativeReplay(Path(str(self._replay_path)))
            frame_id = 0
            last_ts: float | None = None
            t0_wall = time.time()
            try:
                while not self._stop.is_set():
                    nxt = rep.next()
                    if nxt is None:
                        break
                    rgb, depth_m, ts, intr = nxt
                    if last_ts is None:
                        last_ts = ts
                        t0_wall = time.time()

                    # replay timing (best-effort)
                    dt_src = ts - last_ts
                    if dt_src > 0:
                        time.sleep(min(0.2, dt_src))
                    last_ts = ts

                    frame_id += 1
                    pkt = FramePacket(
                        rgb=rgb,
                        depth_m=depth_m,
                        timestamp_s=ts,
                        frame_id=frame_id,
                        intrinsics=intr,
                        device_serial=None,
                    )
                    self._frame_bus.publish(pkt)

                    # metrics (replay)
                    valid = float(np.count_nonzero(depth_m > 0))
                    total = float(depth_m.size)
                    depth_valid_pct = 100.0 * valid / total if total > 0 else 0.0
                    fps = 0.0
                    if frame_id > 1:
                        fps = frame_id / max(1e-6, (time.time() - t0_wall))
                    self._update_metrics(fps=fps, latency_ms=0.0, depth_valid_pct=depth_valid_pct)
            finally:
                rep.close()
                self._event_log.append("Replay (native) finished")
                self._set_state(CameraState.DISCONNECTED)
            return

        import sys
        
        # Warn about macOS limitations
        if sys.platform == "darwin":
            self._event_log.append("⚠️  RealSense SDK on macOS has known stability issues")
            self._event_log.append("⚠️  Camera may crash during initialization")
            self._event_log.append("⚠️  Consider using --sim mode for development")
        
        try:
            import pyrealsense2 as rs  # type: ignore
        except Exception as e:
            self._event_log.append(f"RealSense bindings unavailable: {e}")
            self._set_state(CameraState.DISCONNECTED)
            return

        align = None
        pipeline = None
        last_frame_time = 0.0
        frame_id = 0
        fps_window: list[float] = []

        def start_pipeline() -> tuple["rs.pipeline", "rs.align", "rs.pipeline_profile"]:
            try:
                pl = rs.pipeline()
                cfg = rs.config()

                if self._replay_path:
                    cfg.enable_device_from_file(self._replay_path, repeat_playback=False)
                else:
                    # Typical defaults: 848x480 @ 30
                    cfg.enable_stream(rs.stream.color, 848, 480, rs.format.bgr8, 30)
                    cfg.enable_stream(rs.stream.depth, 848, 480, rs.format.z16, 30)

                prof = pl.start(cfg)
                al = rs.align(rs.stream.color)
                return pl, al, prof
            except Exception as e:
                self._event_log.append(f"❌ Failed to start RealSense pipeline: {e}")
                if sys.platform == "darwin":
                    self._event_log.append("💡 Use 'vision-console run --sim' for development on macOS")
                raise

        while not self._stop.is_set():
            try:
                if pipeline is None:
                    self._set_state(CameraState.RECONNECTING)
                    self._event_log.append("Connecting to RealSense…")
                    pipeline, align, profile = start_pipeline()

                    try:
                        dev = profile.get_device()
                        self._device_serial = dev.get_info(rs.camera_info.serial_number)
                    except Exception:
                        self._device_serial = None

                    self._set_state(CameraState.CONNECTED)
                    self._event_log.append("RealSense connected")

                assert pipeline is not None and align is not None

                frames = pipeline.wait_for_frames(timeout_ms=int(self._cfg.frame_timeout_s * 1000))
                frames = align.process(frames)

                color = frames.get_color_frame()
                depth = frames.get_depth_frame()

                if not color or not depth:
                    continue

                ts_s = time.time()
                hw_ts_s = float(color.get_timestamp()) / 1000.0
                latency_ms = max(0.0, (ts_s - hw_ts_s) * 1000.0)

                color_np = np.asanyarray(color.get_data())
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

                valid = float(np.count_nonzero(depth_m > 0))
                total = float(depth_m.size)
                depth_valid_pct = 100.0 * valid / total if total > 0 else 0.0

                frame_id += 1
                pkt = FramePacket(
                    rgb=color_np,
                    depth_m=depth_m,
                    timestamp_s=ts_s,
                    frame_id=frame_id,
                    intrinsics=intrinsics,
                    device_serial=self._device_serial,
                )

                self._frame_bus.publish(pkt)

                fps_window.append(ts_s)
                cutoff = ts_s - 2.0
                while fps_window and fps_window[0] < cutoff:
                    fps_window.pop(0)
                fps = (len(fps_window) - 1) / (fps_window[-1] - fps_window[0]) if len(fps_window) > 1 else 0.0

                self._update_metrics(fps=fps, latency_ms=latency_ms, depth_valid_pct=depth_valid_pct)
                last_frame_time = ts_s

            except Exception as e:
                # any exception: attempt reconnect
                self._event_log.append(f"Camera error: {type(e).__name__}: {e}")
                self._set_state(CameraState.RECONNECTING)
                try:
                    if pipeline is not None:
                        pipeline.stop()
                except Exception:
                    pass
                pipeline = None
                align = None

                # brief backoff
                time.sleep(0.5)

        try:
            if pipeline is not None:
                pipeline.stop()
        except Exception:
            pass
        self._set_state(CameraState.DISCONNECTED)
        self._event_log.append("Capture stopped")
