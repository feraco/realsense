#!/bin/bash
set -e

echo "=========================================="
echo "Vision Console - Raspberry Pi Setup"
echo "=========================================="
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Check if running on ARM
ARCH=$(uname -m)
if [[ "$ARCH" != "aarch64" && "$ARCH" != "armv7l" ]]; then
    echo -e "${RED}Error: This script is for ARM devices (Raspberry Pi).${NC}"
    echo "Detected architecture: $ARCH"
    exit 1
fi

echo -e "${GREEN}✓ Detected ARM architecture: $ARCH${NC}"

# Check if running as root
if [[ $EUID -eq 0 ]]; then
   echo -e "${RED}Error: Don't run as root (no sudo needed)${NC}"
   echo "The script will prompt for sudo when needed."
   exit 1
fi

# Detect Pi model
PI_MODEL="Unknown"
if [ -f /proc/device-tree/model ]; then
    PI_MODEL=$(cat /proc/device-tree/model)
    echo "Raspberry Pi Model: $PI_MODEL"
fi

# Check RAM
TOTAL_RAM=$(free -m | awk '/^Mem:/{print $2}')
echo "Total RAM: ${TOTAL_RAM}MB"

if [ "$TOTAL_RAM" -lt 3800 ]; then
    echo -e "${YELLOW}⚠ Warning: Less than 4GB RAM detected.${NC}"
    echo "Consider using simulated mode or low-resolution settings."
fi

# Update system
echo ""
echo -e "${YELLOW}Step 1: Updating system packages...${NC}"
sudo apt-get update

# Install system dependencies
echo ""
echo -e "${YELLOW}Step 2: Installing system dependencies...${NC}"
sudo apt-get install -y \
    git \
    cmake \
    build-essential \
    pkg-config \
    libssl-dev \
    libusb-1.0-0-dev \
    libudev-dev \
    python3-dev \
    python3-pip \
    python3-venv \
    curl \
    wget

echo -e "${GREEN}✓ System dependencies installed${NC}"

# Install Intel RealSense SDK
echo ""
echo -e "${YELLOW}Step 3: Installing Intel RealSense SDK...${NC}"

# Add Intel repository key
if ! apt-key list 2>/dev/null | grep -q "Intel"; then
    echo "Adding Intel RealSense repository key..."
    sudo apt-key adv --keyserver keyserver.ubuntu.com --recv-key F6E65AC044F831AC80A06380C8B3A55A6F3EFCDE || \
    sudo apt-key adv --keyserver hkp://keyserver.ubuntu.com:80 --recv-key F6E65AC044F831AC80A06380C8B3A55A6F3EFCDE
fi

# Add repository
UBUNTU_CODENAME=$(lsb_release -cs)
if ! grep -q "librealsense.intel.com" /etc/apt/sources.list /etc/apt/sources.list.d/* 2>/dev/null; then
    echo "Adding Intel RealSense repository..."
    sudo add-apt-repository "deb https://librealsense.intel.com/Debian/apt-repo $UBUNTU_CODENAME main" -u
fi

# Install RealSense packages
echo "Installing librealsense2..."
sudo apt-get install -y \
    librealsense2-dkms \
    librealsense2-utils \
    librealsense2-dev

echo -e "${GREEN}✓ Intel RealSense SDK installed${NC}"

# Configure USB
echo ""
echo -e "${YELLOW}Step 4: Configuring USB permissions and power...${NC}"

# USB current limit (Pi 4/5)
if ! grep -q "usb_max_current_enable=1" /boot/config.txt 2>/dev/null && \
   ! grep -q "usb_max_current_enable=1" /boot/firmware/config.txt 2>/dev/null; then
    echo "Enabling USB max current..."
    if [ -f /boot/config.txt ]; then
        echo "usb_max_current_enable=1" | sudo tee -a /boot/config.txt
    elif [ -f /boot/firmware/config.txt ]; then
        echo "usb_max_current_enable=1" | sudo tee -a /boot/firmware/config.txt
    fi
fi

# udev rules
if [ ! -f /etc/udev/rules.d/99-realsense-libusb.rules ]; then
    echo "Creating udev rules..."
    echo 'SUBSYSTEM=="usb", ATTRS{idVendor}=="8086", MODE="0666"' | sudo tee /etc/udev/rules.d/99-realsense-libusb.rules
    sudo udevadm control --reload-rules
    sudo udevadm trigger
fi

# Add to video group
if ! groups | grep -q video; then
    echo "Adding user to video group..."
    sudo usermod -a -G video $USER
    echo -e "${YELLOW}Note: Logout/login required for group changes.${NC}"
fi

echo -e "${GREEN}✓ USB configured${NC}"

# Install Poetry
echo ""
echo -e "${YELLOW}Step 5: Installing Poetry...${NC}"

if ! command -v poetry &> /dev/null; then
    curl -sSL https://install.python-poetry.org | python3 -
    export PATH="$HOME/.local/bin:$PATH"
    
    if ! grep -q "/.local/bin" ~/.bashrc; then
        echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
    fi
    
    echo -e "${GREEN}✓ Poetry installed${NC}"
else
    echo -e "${GREEN}✓ Poetry already installed${NC}"
fi

# Ensure Poetry available
export PATH="$HOME/.local/bin:$PATH"
if ! command -v poetry &> /dev/null; then
    echo -e "${RED}Error: Poetry not in PATH${NC}"
    exit 1
fi

# Install Python dependencies
echo ""
echo -e "${YELLOW}Step 6: Installing Python dependencies...${NC}"
echo "This may take 10-15 minutes on Raspberry Pi..."
poetry install --with realsense

echo -e "${GREEN}✓ Python dependencies installed${NC}"

# Test camera
echo ""
echo -e "${YELLOW}Step 7: Testing RealSense camera...${NC}"

if poetry run python -c "import pyrealsense2 as rs; ctx = rs.context(); devices = ctx.query_devices(); print(f'Found {len(devices)} device(s)'); exit(0 if len(devices) > 0 else 1)" 2>/dev/null; then
    echo -e "${GREEN}✓ Camera detected${NC}"
else
    echo -e "${YELLOW}⚠ No camera detected. Connect camera and verify USB.${NC}"
    echo "Test later with: realsense-viewer"
fi

# Performance recommendations
echo ""
echo -e "${YELLOW}=========================================="
echo "Raspberry Pi Performance Tips"
echo "==========================================${NC}"
echo ""
echo "For stable operation on Raspberry Pi:"
echo ""
echo "1. Use lower resolution:"
echo "   poetry run vision-console run --width 640 --height 480 --fps 15"
echo ""
echo "2. Monitor temperature:"
echo "   watch -n 1 vcgencmd measure_temp"
echo ""
echo "3. Check USB power:"
echo "   vcgencmd get_throttled"
echo "   (should be 0x0, if not: use powered USB hub)"
echo ""
echo "4. Increase GPU memory (edit /boot/config.txt):"
echo "   gpu_mem=256"
echo ""
echo "5. Increase swap for 4GB models:"
echo "   sudo nano /etc/dphys-swapfile"
echo "   Set CONF_SWAPSIZE=2048"
echo ""

# Check throttling
THROTTLED=$(vcgencmd get_throttled 2>/dev/null | cut -d= -f2)
if [ "$THROTTLED" != "0x0" ]; then
    echo -e "${RED}⚠ WARNING: System throttling detected!${NC}"
    echo "This usually means:"
    echo "- Under-voltage (weak power supply)"
    echo "- Over-temperature (add heatsink/fan)"
    echo "Current status: $THROTTLED"
    echo ""
fi

# Final message
echo ""
echo -e "${GREEN}=========================================="
echo "Setup Complete!"
echo "==========================================${NC}"
echo ""
echo "Start the application (Pi-optimized settings):"
echo "  cd $(pwd)"
echo "  poetry run vision-console run"
echo ""
echo "Or with explicit low-resolution mode:"
echo "  poetry run vision-console run --width 640 --height 480 --fps 15"
echo ""
echo "Dashboard will be at:"
echo "  http://localhost:8080"
echo "  http://$(hostname -I | awk '{print $1}'):8080"
echo ""
echo "For development without camera:"
echo "  poetry run vision-console run --sim"
echo ""
echo "See RPI_SETUP.md for detailed configuration options."
echo ""

if ! groups | grep -q video; then
    echo -e "${YELLOW}⚠ Remember to logout/login for USB permissions!${NC}"
fi

echo -e "${GREEN}Happy hacking!${NC}"
