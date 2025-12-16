from __future__ import annotations

from dataclasses import dataclass

from nicegui import ui


@dataclass(slots=True)
class StatusChips:
    fps: ui.chip
    latency: ui.chip
    state: ui.chip
    depth_valid: ui.chip
    dropped: ui.chip


def make_status_chips() -> StatusChips:
    with ui.row().classes("items-center gap-2").style("flex-wrap: wrap"):
        fps = ui.chip("FPS: —").props("outline")
        latency = ui.chip("Latency: —").props("outline")
        state = ui.chip("Camera: —").props("outline")
        depth_valid = ui.chip("Depth valid: —").props("outline")
        dropped = ui.chip("Dropped: —").props("outline")
    return StatusChips(fps=fps, latency=latency, state=state, depth_valid=depth_valid, dropped=dropped)


def make_event_log() -> ui.log:
    return ui.log(max_lines=300).classes("w-full")
