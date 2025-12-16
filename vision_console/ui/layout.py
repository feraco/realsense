from __future__ import annotations

from pathlib import Path
from threading import Thread

import cv2
import numpy as np
from nicegui import ui

from vision_console.config import AppConfig
from vision_console.core.bus import FrameBus
from vision_console.core.logging import EventLog
from vision_console.core.models import FramePacket
from vision_console.modules.click_to_3d import ClickTo3D
from vision_console.modules.depth_view import depth_to_colormap_jpeg_data_url
from vision_console.modules.diagnostics import snapshot
from vision_console.modules.rgb_view import bgr_to_jpeg_data_url
from vision_console.realsense.pipeline import CaptureController
from vision_console.ui.processor import FrameProcessor


def build_layout(*, frame_bus: FrameBus[FramePacket], capture: CaptureController, cfg: AppConfig, event_log: EventLog) -> None:
    # state
    click = ClickTo3D(window=cfg.click_window)

    processor = FrameProcessor(frame_bus=frame_bus, cfg=cfg, event_log=event_log)
    processor.start()

    zmin = cfg.obstacle_z_min_m
    zmax = cfg.obstacle_z_max_m

    # UI
    with ui.header().classes("justify-between items-center"):
        ui.label("vision-console").classes("text-lg font-semibold")
        chips = _status_chips()

    # NiceGUI drawers are top-level layout elements and must not be nested.
    with ui.right_drawer(value=True, bordered=True):
        ui.label("Modules").classes("text-base font-semibold")
        t_rgb = ui.switch("RGB", value=True)
        t_depth = ui.switch("Depth", value=True)
        t_pc = ui.switch("Point cloud", value=True)
        t_click = ui.switch("Click-to-3D", value=True)
        t_floor = ui.switch("Floor + obstacle", value=True)
        t_diag = ui.switch("Diagnostics", value=True)

        ui.separator()
        ui.label("Depth view")
        s_zmin = ui.slider(min=0.1, max=10.0, value=zmin, step=0.1).props("label")
        s_zmax = ui.slider(min=0.2, max=10.0, value=zmax, step=0.1).props("label")

        ui.separator()
        ui.label("Obstacle height (m)")
        s_h = ui.slider(min=0.02, max=1.0, value=cfg.obstacle_height_threshold_m, step=0.01).props("label")

    with ui.row().classes("w-full"):
        with ui.column().classes("grow"):
            with ui.row().classes("w-full gap-4"):
                rgb_img = ui.interactive_image().classes("w-full")
                depth_img = ui.image().classes("w-full")
            placeholder = ui.label("No frames yet (connect a RealSense or start replay)").classes("text-sm text-gray-500")
            pc_img = ui.image().classes("w-full")

            ui.separator()
            ui.label("Event log")
            log_widget = ui.log(max_lines=300).classes("w-full")

            with ui.row().classes("items-center gap-2"):
                rec_out = ui.input(label="Record out", value="sample.bag").props("dense")
                rec_seconds = ui.number(label="Seconds", value=10, min=1, max=600, step=1).props("dense")
                ui.button(
                    "Record",
                    on_click=lambda: _record_ui(event_log, rec_out.value, float(rec_seconds.value or 10)),
                )
                rep_file = ui.input(label="Replay file", value="sample.bag").props("dense")
                ui.button("Replay", on_click=lambda: _replay_ui(event_log, capture, rep_file.value))
                ui.button("Live", on_click=lambda: _live_ui(event_log, capture))
                ui.button("Sim", on_click=lambda: _sim_ui(event_log, capture))

    def sync_log() -> None:
        # append only newest lines (simple)
        log_widget.clear()
        for line in event_log.items():
            log_widget.push(line)

    def on_rgb_click(e) -> None:
        if not t_click.value:
            return
        frame = frame_bus.latest()
        if frame is None:
            event_log.append("Click: no frame")
            sync_log()
            return

        # NiceGUI interactive_image gives relative coords in pixels of displayed image.
        # We use the original frame coords by scaling.
        try:
            x = int(e.image_x)
            y = int(e.image_y)
        except Exception:
            return

        # Clamp to frame bounds
        h, w = frame.rgb.shape[:2]
        x = max(0, min(w - 1, x))
        y = max(0, min(h - 1, y))

        res = click.compute(frame, x=x, y=y)
        if res is None:
            event_log.append(f"Click ({x},{y}): No depth")
        else:
            event_log.append(f"Click ({x},{y}) -> (X,Y,Z)=({res.x_m:.3f},{res.y_m:.3f},{res.z_m:.3f}) m")

        # crosshair overlay
        rgb_img.content = [
            {"type": "line", "x1": x - 12, "y1": y, "x2": x + 12, "y2": y, "color": "#ff0000", "width": 2},
            {"type": "line", "x1": x, "y1": y - 12, "x2": x, "y2": y + 12, "color": "#ff0000", "width": 2},
        ]
        sync_log()

    rgb_img.on("image_click", on_rgb_click)

    def update_ui() -> None:
        nonlocal zmin, zmax

        # Start capture lazily once UI is up
        capture.start()

        frame = frame_bus.latest()

        # chips
        if t_diag.value:
            s = snapshot(capture.stats())
            chips[0].text = f"FPS: {s.fps:.1f}"
            chips[1].text = f"Latency: {s.latency_ms:.0f} ms"
            chips[2].text = f"Camera: {s.camera_state}"
            chips[3].text = f"Depth valid: {s.depth_valid_pct:.1f}%"
            chips[4].text = f"Dropped: {s.dropped_frames}"
        else:
            chips[0].text = "FPS: —"
            chips[1].text = "Latency: —"
            chips[2].text = "Camera: —"
            chips[3].text = "Depth valid: —"
            chips[4].text = "Dropped: —"

        if frame is None:
            rgb_img.source = ""
            depth_img.source = ""
            pc_img.source = ""
            placeholder.set_visibility(True)
            return

        placeholder.set_visibility(False)

        zmin = float(s_zmin.value)
        zmax = float(s_zmax.value)

        processor.set_enabled(floor=bool(t_floor.value), pointcloud=bool(t_pc.value))
        processor.set_thresholds(zmin=zmin, zmax=zmax, obstacle_height_m=float(s_h.value))

        out = processor.outputs()

        # RGB + optional floor overlay
        rgb_bgr = frame.rgb
        overlay_bgr = rgb_bgr

        if t_floor.value and out.obstacle_mask is not None:
            overlay_bgr = _apply_mask(rgb_bgr, out.obstacle_mask)
            if out.obstacle_points > 0:
                event_log.append(
                    f"Obstacles: {out.obstacle_points} pts"
                    + (f", minZ={out.obstacle_min_z_m:.2f} m" if out.obstacle_min_z_m else "")
                )

        if t_rgb.value:
            rgb_img.source = bgr_to_jpeg_data_url(overlay_bgr, max_width=cfg.rgb_max_width)
        else:
            rgb_img.source = ""

        if t_depth.value:
            depth_img.source = depth_to_colormap_jpeg_data_url(frame.depth_m, max_width=cfg.rgb_max_width, z_min=zmin, z_max=zmax)
        else:
            depth_img.source = ""

        if t_pc.value:
            pc_img.source = out.pointcloud_image_url
        else:
            pc_img.source = ""

        sync_log()

    ui.timer(0.1, update_ui)


def _status_chips():
    row = ui.row().classes("items-center gap-2")
    with row:
        a = ui.chip("FPS: —").props("outline")
        b = ui.chip("Latency: —").props("outline")
        c = ui.chip("Camera: —").props("outline")
        d = ui.chip("Depth valid: —").props("outline")
        e = ui.chip("Dropped: —").props("outline")
    return (a, b, c, d, e)


def _apply_mask(rgb_bgr: np.ndarray, mask: np.ndarray) -> np.ndarray:
    if mask is None or mask.size == 0:
        return rgb_bgr
    if mask.dtype != np.uint8:
        mask = mask.astype(np.uint8)
    m = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)
    overlay = rgb_bgr.copy()
    overlay[m > 0] = (0, 0, 255)
    return cv2.addWeighted(rgb_bgr, 0.75, overlay, 0.25, 0.0)


def _record_ui(event_log: EventLog, out: str, seconds: float) -> None:
    from vision_console.realsense.recording import record_cli

    def run() -> None:
        event_log.append(f"Record start: {out} ({seconds:.1f}s)")
        try:
            record_cli(out=Path(out), seconds=seconds)
            event_log.append("Record done")
        except Exception as e:
            event_log.append(f"Record failed: {type(e).__name__}: {e}")

    Thread(target=run, name="record-cli", daemon=True).start()


def _replay_ui(event_log: EventLog, capture: CaptureController, path: str) -> None:
    event_log.append(f"Replay start: {path}")
    capture.switch_source(path)


def _live_ui(event_log: EventLog, capture: CaptureController) -> None:
    event_log.append("Switch to live camera")
    capture.switch_source(None)


def _sim_ui(event_log: EventLog, capture: CaptureController) -> None:
    event_log.append("Switch to simulated camera")
    capture.switch_source("sim")
