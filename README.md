# vision-console

Local-only browser dashboard (NiceGUI) for Intel RealSense:
- RGB + aligned depth (meters)
- Point cloud view (Open3D rendered to an image)
- Toggleable modules (no restart)
- Record/replay (prefers RealSense `.bag`; falls back to app-native `.vcr`)

## Requirements

- Python 3.10–3.12 (3.11 recommended)
- Intel RealSense SDK (librealsense) + a supported camera (e.g., D435/D455)

## Setup

### Ubuntu (recommended)

Install librealsense per Intel’s instructions, then:

```bash
cd /Users/wwhs-research/Documents/realsense
python -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install poetry
poetry install
```

### macOS

RealSense support depends on your local librealsense setup.

```bash
cd /Users/wwhs-research/Documents/realsense
python -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install poetry
poetry install
```

## Run

### Dashboard

```bash
poetry run vision-console run
```

### Dashboard (simulated camera, no RealSense needed)

```bash
poetry run vision-console run --sim
```

### Headless capture (RealSense to disk, no UI)

Requires RealSense hardware + pyrealsense2 (Linux only):

```bash
# Install optional RealSense support (Linux)
poetry install --with realsense

# Capture 30 seconds of RGB+depth to ./frames/
poetry run vision-console capture --out frames --seconds 30
```

If no camera is connected, the UI still launches with placeholders.

### Record

Preferred output: `.bag`

```bash
poetry run vision-console record --out sample.bag --seconds 10
```

Fallback output: `.vcr`

```bash
poetry run vision-console record --out sample.vcr --seconds 10
```

### Replay

```bash
poetry run vision-console replay sample.bag
# or
poetry run vision-console replay sample.vcr
```

## Troubleshooting

- **pyrealsense2 import fails**: librealsense (and its Python bindings) are not installed for your environment.
- **No depth / 0 depth**: ensure adequate IR texture/lighting and correct sensor preset.
- **Point cloud view blank**: Open3D offscreen rendering can fail on headless systems without EGL/OSMesa. The app will fall back to a placeholder.

## Development

```bash
poetry run ruff check .
poetry run black --check .
poetry run pytest
```
