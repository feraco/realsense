from __future__ import annotations

from pathlib import Path

import typer

from vision_console.main import run_dashboard
from vision_console.realsense.recording import record_cli, replay_cli
from vision_console.headless import capture_headless
from vision_console.config import AppConfig

app = typer.Typer(add_completion=False, no_args_is_help=True)


@app.command("run")
def run(sim: bool = typer.Option(False, "--sim", help="Use simulated camera source")) -> None:
    """Launch the local NiceGUI dashboard."""
    import sys
    
    if not sim and sys.platform == "darwin":
        typer.echo("⚠️  Warning: RealSense SDK has stability issues on macOS", err=True)
        typer.echo("⚠️  The application may crash when accessing the camera", err=True)
        typer.echo("💡 Tip: Use 'vision-console run --sim' for stable development\n", err=True)

    run_dashboard(replay_path="sim" if sim else None)


@app.command("record")
def record(out: Path = typer.Option(..., "--out"), seconds: float = typer.Option(10.0, "--seconds")) -> None:
    """Record from a live RealSense device to `.bag` (preferred) or `.vcr` (fallback)."""

    record_cli(out=out, seconds=seconds)


@app.command("replay")
def replay(file: Path) -> None:
    """Replay a `.bag` or `.vcr` recording in the dashboard pipeline."""

    replay_cli(file=file)


@app.command("capture")
def capture(
    out: Path = typer.Option(..., "--out", help="Output directory for frames"),
    seconds: float = typer.Option(10.0, "--seconds", help="Capture duration"),
) -> None:
    """Capture RGB+depth frames from RealSense to disk (no UI)."""

    capture_headless(out_dir=out, seconds=seconds, cfg=AppConfig())


if __name__ == "__main__":
    app()
