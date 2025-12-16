# Vision Console - NVIDIA Jetson Deployment Guide

## Prerequisites

- NVIDIA Jetson device (Nano, Xavier NX, AGX Xavier, Orin, etc.)
- JetPack 4.6+ or JetPack 5.x installed
- Ubuntu 18.04/20.04/22.04 (depending on JetPack version)
- Intel RealSense camera (D435, D455, L515, etc.)
- Internet connection for downloading dependencies

## Quick Start

```bash
# Clone the repository to your Jetson
git clone <your-repo-url> vision-console
cd vision-console

# Run the automated setup script
chmod +x scripts/setup_jetson.sh
./scripts/setup_jetson.sh

# Activate the environment and run
poetry run vision-console run
```

The dashboard will be available at `http://<jetson-ip>:8080`

## Manual Installation Steps

### 1. Install System Dependencies

```bash
# Update package lists
sudo apt-get update

# Install build tools
sudo apt-get install -y \
    git cmake build-essential \
    pkg-config \
    libssl-dev \
    libusb-1.0-0-dev \
    libudev-dev \
    python3-dev \
    python3-pip \
    python3-venv

# Install Intel RealSense SDK
sudo apt-key adv --keyserver keyserver.ubuntu.com --recv-key F6E65AC044F831AC80A06380C8B3A55A6F3EFCDE || \
sudo apt-key adv --keyserver hkp://keyserver.ubuntu.com:80 --recv-key F6E65AC044F831AC80A06380C8B3A55A6F3EFCDE

# For Ubuntu 20.04 (JetPack 4.6+)
sudo add-apt-repository "deb https://librealsense.intel.com/Debian/apt-repo $(lsb_release -cs) main" -u

sudo apt-get install -y \
    librealsense2-dkms \
    librealsense2-utils \
    librealsense2-dev

# Verify installation
realsense-viewer  # Should open the RealSense viewer
```

### 2. Install Python Build Dependencies

```bash
# Install Poetry
curl -sSL https://install.python-poetry.org | python3 -

# Add Poetry to PATH
export PATH="$HOME/.local/bin:$PATH"
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc

# Verify Poetry installation
poetry --version
```

### 3. Build and Install Vision Console

```bash
cd vision-console

# Install Python dependencies (including pyrealsense2)
poetry install --with realsense

# Test RealSense connection
poetry run python scripts/test_camera.py
```

### 4. Configure USB Permissions

```bash
# Copy udev rules for RealSense
sudo cp /etc/udev/rules.d/99-realsense-libusb.rules /etc/udev/rules.d/ || \
echo 'SUBSYSTEM=="usb", ATTRS{idVendor}=="8086", MODE="0666"' | sudo tee /etc/udev/rules.d/99-realsense-libusb.rules

# Reload udev rules
sudo udevadm control --reload-rules && sudo udevadm trigger

# Add user to video group
sudo usermod -a -G video $USER

# Logout and login for group changes to take effect
```

### 5. Run the Application

```bash
# Start the dashboard
poetry run vision-console run

# Or run headless capture
poetry run vision-console capture --duration 60 --output data/capture.bag

# Or start recording session
poetry run vision-console record --output data/session.bag
```

## Performance Optimization for Jetson

### Enable Maximum Performance Mode

```bash
# Set maximum clock speeds (requires sudo)
sudo nvpmodel -m 0  # Maximum performance mode
sudo jetson_clocks  # Enable maximum clock speeds
```

### Monitor Resource Usage

```bash
# Install jetson-stats for monitoring
sudo -H pip3 install -U jetson-stats

# Run monitoring tool
jtop
```

### Adjust Frame Processing

Edit the configuration to reduce processing load:

```python
# In vision_console/realsense/pipeline.py
# Reduce resolution for better performance
config.enable_stream(rs.stream.depth, 640, 480, rs.format.z16, 30)
config.enable_stream(rs.stream.color, 640, 480, rs.format.bgr8, 30)
```

## Network Access

### Access Dashboard from Another Computer

```bash
# Find Jetson IP address
hostname -I

# Dashboard will be accessible at:
# http://<jetson-ip>:8080
```

### Auto-start on Boot (Optional)

Create a systemd service:

```bash
sudo nano /etc/systemd/system/vision-console.service
```

Add the following content:

```ini
[Unit]
Description=Vision Console Dashboard
After=network.target

[Service]
Type=simple
User=<your-username>
WorkingDirectory=/home/<your-username>/vision-console
ExecStart=/home/<your-username>/.local/bin/poetry run vision-console run
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start the service:

```bash
sudo systemctl enable vision-console.service
sudo systemctl start vision-console.service
sudo systemctl status vision-console.service
```

## Troubleshooting

### Camera Not Detected

```bash
# List USB devices
lsusb | grep Intel

# Test with realsense-viewer
realsense-viewer

# Check permissions
ls -l /dev/video*
```

### Out of Memory Issues

```bash
# Increase swap space
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

### Python Package Build Failures

```bash
# Install pre-built wheels when available
poetry run pip install --upgrade pip wheel setuptools

# For Open3D on Jetson, you may need to build from source or use pre-built wheels
# Check: http://www.open3d.org/docs/release/arm.html
```

## Camera Configuration

### Recommended Settings for Jetson Nano

```python
# Lower resolution for Nano's limited compute
WIDTH = 640
HEIGHT = 480
FPS = 15  # Reduce from 30 to save CPU

# Disable heavy processing
ENABLE_POINTCLOUD = False  # Set to True only on Xavier/Orin
ENABLE_FLOOR_DETECTION = False
```

### Recommended Settings for Xavier/Orin

```python
# Full resolution for more powerful Jetsons
WIDTH = 1280
HEIGHT = 720
FPS = 30

# Enable all features
ENABLE_POINTCLOUD = True
ENABLE_FLOOR_DETECTION = True
```

## Data Storage

```bash
# Save recordings to external storage if using SD card
mkdir -p /media/<username>/external_drive/vision_data
ln -s /media/<username>/external_drive/vision_data ~/vision-console/data
```

## Remote Development

### SSH Access

```bash
# From your development machine
ssh <username>@<jetson-ip>

# Enable X11 forwarding for GUI tools
ssh -X <username>@<jetson-ip>
```

### VS Code Remote Development

1. Install "Remote - SSH" extension in VS Code
2. Connect to Jetson: `ssh <username>@<jetson-ip>`
3. Open the vision-console folder
4. Development environment will be fully functional

## Additional Resources

- [JetPack SDK Documentation](https://developer.nvidia.com/embedded/jetpack)
- [Intel RealSense SDK](https://github.com/IntelRealSense/librealsense)
- [NiceGUI Documentation](https://nicegui.io/)
- [Open3D on ARM](http://www.open3d.org/docs/release/arm.html)
