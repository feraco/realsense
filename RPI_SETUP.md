# Vision Console - Raspberry Pi Deployment Guide

## Compatibility Matrix

| Model | RAM | Status | Recommended Settings |
|-------|-----|--------|---------------------|
| **Pi 5** | 8GB | ✅ Excellent | Full features, 640x480@30fps |
| **Pi 4** | 8GB | ✅ Good | Disable pointcloud, 640x480@15fps |
| **Pi 4** | 4GB | ⚠️ Limited | Sim mode or low-res only |
| **Pi 3** | 1GB | ❌ Not Recommended | Too slow for real-time processing |

## Key Differences from Jetson

- **CPU Performance**: Raspberry Pi is ~3-5x slower than Jetson for compute tasks
- **No GPU Acceleration**: Limited CUDA/GPU support compared to Jetson
- **USB Power**: May require powered USB hub for RealSense camera
- **Memory**: More limited, especially on 4GB models

## Prerequisites

- Raspberry Pi 4 (8GB recommended) or Pi 5
- Raspberry Pi OS (64-bit) or Ubuntu 22.04 ARM64
- Intel RealSense camera (D435, D455, L515, etc.)
- **Powered USB hub recommended** for camera power stability
- MicroSD card (32GB+ recommended for data storage)
- Internet connection

## Quick Start

```bash
# Clone the repository to your Pi
git clone <your-repo-url> vision-console
cd vision-console

# Run the automated setup script
chmod +x scripts/setup_rpi.sh
./scripts/setup_rpi.sh

# Activate and run with Pi-optimized settings
poetry run vision-console run
```

Dashboard available at `http://<pi-ip>:8080`

## Manual Installation

### 1. System Preparation

```bash
# Update system
sudo apt-get update
sudo apt-get upgrade -y

# Install build dependencies
sudo apt-get install -y \
    git cmake build-essential \
    pkg-config \
    libssl-dev \
    libusb-1.0-0-dev \
    libudev-dev \
    python3-dev \
    python3-pip \
    python3-venv
```

### 2. Install Intel RealSense SDK

```bash
# Add Intel repository
sudo apt-key adv --keyserver keyserver.ubuntu.com --recv-key F6E65AC044F831AC80A06380C8B3A55A6F3EFCDE

# For Raspberry Pi OS or Ubuntu
sudo add-apt-repository "deb https://librealsense.intel.com/Debian/apt-repo $(lsb_release -cs) main"

sudo apt-get update
sudo apt-get install -y \
    librealsense2-dkms \
    librealsense2-utils \
    librealsense2-dev

# Test camera
realsense-viewer
```

### 3. Install Poetry

```bash
curl -sSL https://install.python-poetry.org | python3 -
export PATH="$HOME/.local/bin:$PATH"
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
```

### 4. Install Application

```bash
cd vision-console

# Install with RealSense support
poetry install --with realsense

# Test camera detection
poetry run python scripts/test_camera.py
```

### 5. Configure USB

```bash
# Increase USB current limit (Pi 4 only)
echo "usb_max_current_enable=1" | sudo tee -a /boot/config.txt

# Set udev rules
echo 'SUBSYSTEM=="usb", ATTRS{idVendor}=="8086", MODE="0666"' | sudo tee /etc/udev/rules.d/99-realsense-libusb.rules
sudo udevadm control --reload-rules
sudo udevadm trigger

# Add user to video group
sudo usermod -a -G video $USER

# Reboot for changes to take effect
sudo reboot
```

## Performance Optimization for Raspberry Pi

### Critical Settings for Stable Operation

Create a Pi-specific configuration file:

```bash
# Create config override
mkdir -p ~/.config/vision-console
cat > ~/.config/vision-console/rpi.yaml << EOF
# Raspberry Pi optimized settings

camera:
  # Lower resolution for better performance
  width: 640
  height: 480
  fps: 15  # 15fps instead of 30fps
  
processing:
  # Disable heavy features
  enable_pointcloud: false
  enable_floor_detection: false
  
  # Reduce processing load
  depth_colormap: true  # Keep this, it's fast
  click_to_3d: true     # Keep this, it's lightweight
  
performance:
  # Memory management
  frame_buffer_size: 3  # Smaller ring buffer
  jpeg_quality: 75      # Lower quality = less CPU
EOF
```

### Run with Optimized Settings

```bash
# Lower resolution mode (recommended for Pi 4)
poetry run vision-console run --width 640 --height 480 --fps 15

# Simulated mode for UI development
poetry run vision-console run --sim

# Headless capture (no web UI, less overhead)
poetry run vision-console capture --duration 60 --output data/capture.bag
```

### System-Level Optimizations

```bash
# Increase GPU memory (edit /boot/config.txt)
gpu_mem=256

# Overclock Pi 4 (optional, use heatsink)
over_voltage=6
arm_freq=2000

# Disable unnecessary services
sudo systemctl disable bluetooth
sudo systemctl disable avahi-daemon
```

## Hardware Setup

### USB Power Management

RealSense cameras need stable power. For Raspberry Pi:

1. **Use powered USB hub** (especially for D435/D455)
2. **Short USB cable** (< 1 meter recommended)
3. **Quality power supply** (Official Pi PSU or 5V/3A+)

### Connection Diagram

```
[Power Supply 5V/3A] → [Raspberry Pi 4/5]
                              ↓
                     [Powered USB Hub]
                              ↓
                    [RealSense Camera]
```

### Verify USB Power

```bash
# Check USB power status
vcgencmd get_throttled

# Should return: throttled=0x0 (no throttling)
# If throttled, you need better power supply
```

## Resolution Guidelines

| Resolution | Pi 5 | Pi 4 8GB | Pi 4 4GB | Features |
|------------|------|----------|----------|----------|
| **1280x720@30** | ✅ | ⚠️ | ❌ | Pointcloud OFF |
| **640x480@30** | ✅ | ✅ | ⚠️ | Pointcloud OFF |
| **640x480@15** | ✅ | ✅ | ✅ | All features |
| **424x240@15** | ✅ | ✅ | ✅ | Emergency low-res |

## Monitoring Performance

```bash
# Install monitoring tools
sudo apt-get install -y htop iotop

# Monitor CPU/Memory
htop

# Monitor temperature
watch -n 1 vcgencmd measure_temp

# Should stay below 80°C under load
```

### Expected Frame Rates

| Configuration | Pi 5 | Pi 4 8GB | Pi 4 4GB |
|---------------|------|----------|----------|
| RGB + Depth only | 30fps | 20fps | 15fps |
| + Pointcloud | 15fps | 8fps | ❌ |
| + Floor detection | 10fps | 5fps | ❌ |

## Troubleshooting

### Camera Not Detected

```bash
# List USB devices
lsusb | grep Intel

# Check dmesg for errors
dmesg | grep -i realsense

# Verify permissions
ls -l /dev/video*

# Try different USB port (USB 3.0 ports recommended)
```

### Out of Memory

```bash
# Increase swap space
sudo dphys-swapfile swapoff
sudo nano /etc/dphys-swapfile
# Set: CONF_SWAPSIZE=2048
sudo dphys-swapfile setup
sudo dphys-swapfile swapon

# Or manually
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

### Throttling Issues

```bash
# Check throttling status
vcgencmd get_throttled

# Bit meanings:
# 0: Under-voltage
# 1: ARM frequency capped
# 2: Currently throttled
# 3: Soft temperature limit

# Solutions:
# - Better power supply (official Pi PSU)
# - Active cooling (fan + heatsink)
# - Lower resolution/fps
```

### USB Bandwidth Issues

```bash
# Disable USB autosuspend
echo -1 | sudo tee /sys/module/usbcore/parameters/autosuspend

# Make permanent in /etc/rc.local:
echo "echo -1 > /sys/module/usbcore/parameters/autosuspend" | sudo tee -a /etc/rc.local
```

## Network Access

```bash
# Find Pi IP
hostname -I

# Access from another device
# http://<pi-ip>:8080

# For remote development
ssh pi@<pi-ip>
```

## Recommended Use Cases

### ✅ Good for Raspberry Pi

- **Development/Testing**: UI development with simulated camera
- **Low-rate Capture**: Recording sessions at 15fps for later processing
- **Edge Deployment**: Basic RGB+depth capture without heavy processing
- **Educational**: Learning RealSense SDK and computer vision

### ❌ Not Ideal for Raspberry Pi

- **Real-time Pointcloud**: Too CPU intensive
- **High Frame Rate**: >20fps with processing
- **Complex Processing**: RANSAC, heavy CV algorithms
- **Multiple Cameras**: Single camera only

## Production Deployment

For production edge deployment:

```bash
# Create systemd service
sudo nano /etc/systemd/system/vision-console.service
```

```ini
[Unit]
Description=Vision Console
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/vision-console
ExecStart=/home/pi/.local/bin/poetry run vision-console run --width 640 --height 480 --fps 15
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
# Enable service
sudo systemctl enable vision-console.service
sudo systemctl start vision-console.service
```

## Cost-Performance Comparison

| Device | Cost | Performance | Best For |
|--------|------|-------------|----------|
| **Pi 5 8GB** | $80 | Medium | Development, low-rate capture |
| **Pi 4 8GB** | $75 | Low-Medium | Basic capture, testing |
| **Jetson Nano** | $99 | Medium-High | Real-time processing |
| **Jetson Orin Nano** | $249 | High | Production deployment |

## Summary

**Raspberry Pi CAN run vision-console**, but:
- ✅ Works best with **640x480@15fps**
- ✅ Disable pointcloud and floor detection
- ✅ Use **Pi 4 8GB or Pi 5** minimum
- ✅ Requires **powered USB hub**
- ✅ Perfect for **development and testing**
- ⚠️ Not recommended for **real-time heavy processing**

For production or high-performance needs, consider **Jetson** instead.
