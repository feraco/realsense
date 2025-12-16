from __future__ import annotations

from dataclasses import dataclass

from vision_console.realsense.pipeline import CaptureStats


@dataclass(slots=True)
class DiagnosticsSnapshot:
    fps: float
    latency_ms: float
    depth_valid_pct: float
    dropped_frames: int
    camera_state: str


def snapshot(stats: CaptureStats) -> DiagnosticsSnapshot:
    return DiagnosticsSnapshot(
        fps=float(stats.fps),
        latency_ms=float(stats.latency_ms),
        depth_valid_pct=float(stats.depth_valid_pct),
        dropped_frames=int(stats.dropped_frames),
        camera_state=str(stats.state.value),
    )
