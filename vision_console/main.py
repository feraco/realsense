from __future__ import annotations

from nicegui import ui

from vision_console.config import AppConfig
from vision_console.core.logging import EventLog
from vision_console.core.bus import FrameBus
from vision_console.core.models import FramePacket
from vision_console.realsense.pipeline import CaptureController
from vision_console.ui.layout import build_layout


def run_dashboard(replay_path: str | None = None) -> None:
    cfg = AppConfig()
    frame_bus: FrameBus[FramePacket] = FrameBus(ring_size=60)
    event_log = EventLog(max_items=300)

    capture = CaptureController(frame_bus=frame_bus, event_log=event_log, cfg=cfg, replay_path=replay_path)

    build_layout(frame_bus=frame_bus, capture=capture, cfg=cfg, event_log=event_log)

    ui.run(title="vision-console", reload=False, show=False)
