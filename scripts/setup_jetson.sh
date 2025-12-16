#!/bin/bash
set -e

echo "=========================================="
echo "Vision Console - Jetson Setup Script"
echo "=========================================="
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if running on ARM64
ARCH=$(uname -m)
if [[ "$ARCH" != "aarch64" ]]; then
    echo -e "${RED}Error: This script is designed for ARM64 (Jetson) devices.${NC}"
    echo "Detected architecture: $ARCH"
    exit 1
fi

echo -e "${GREEN}✓ Detected ARM64 architecture${NC}"

# Check if running as root
if [[ $EUID -eq 0 ]]; then
   echo -e "${RED}Error: This script should not be run as root (don't use sudo)${NC}"
   echo "The script will prompt for sudo password when needed."
   exit 1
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

# Add Intel RealSense repository key
if ! apt-key list | grep -q "Intel"; then
    echo "Adding Intel RealSense repository key..."
    sudo apt-key adv --keyserver keyserver.ubuntu.com --recv-key F6E65AC044F831AC80A06380C8B3A55A6F3EFCDE || \
    sudo apt-key adv --keyserver hkp://keyserver.ubuntu.com:80 --recv-key F6E65AC044F831AC80A06380C8B3A55A6F3EFCDE
fi

# Add Intel RealSense repository
UBUNTU_CODENAME=$(lsb_release -cs)
if ! grep -q "librealsense.intel.com" /etc/apt/sources.list /etc/apt/sources.list.d/*; then
    echo "Adding Intel RealSense repository for $UBUNTU_CODENAME..."
    sudo add-apt-repository "deb https://librealsense.intel.com/Debian/apt-repo $UBUNTU_CODENAME main" -u
fi

# Install RealSense packages
echo "Installing librealsense2 packages..."
sudo apt-get install -y \
    librealsense2-dkms \
    librealsense2-utils \
    librealsense2-dev

echo -e "${GREEN}✓ Intel RealSense SDK installed${NC}"

# Configure USB permissions
echo ""
echo -e "${YELLOW}Step 4: Configuring USB permissions...${NC}"

# Check if udev rules exist
if [ ! -f /etc/udev/rules.d/99-realsense-libusb.rules ]; then
    echo "Creating udev rules for RealSense..."
    echo 'SUBSYSTEM=="usb", ATTRS{idVendor}=="8086", MODE="0666"' | sudo tee /etc/udev/rules.d/99-realsense-libusb.rules
    sudo udevadm control --reload-rules
    sudo udevadm trigger
fi

# Add user to video group
if ! groups | grep -q video; then
    echo "Adding user to video group..."
    sudo usermod -a -G video $USER
    echo -e "${YELLOW}Note: You may need to logout and login for group changes to take effect.${NC}"
fi

echo -e "${GREEN}✓ USB permissions configured${NC}"

# Install Poetry
echo ""
echo -e "${YELLOW}Step 5: Installing Poetry...${NC}"

if ! command -v poetry &> /dev/null; then
    curl -sSL https://install.python-poetry.org | python3 -
    export PATH="$HOME/.local/bin:$PATH"
    
    # Add to bashrc if not already there
    if ! grep -q "/.local/bin" ~/.bashrc; then
        echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
    fi
    
    echo -e "${GREEN}✓ Poetry installed${NC}"
else
    echo -e "${GREEN}✓ Poetry already installed${NC}"
fi

# Verify Poetry is available
export PATH="$HOME/.local/bin:$PATH"
if ! command -v poetry &> /dev/null; then
    echo -e "${RED}Error: Poetry installation failed or not in PATH${NC}"
    exit 1
fi

# Install Python dependencies
echo ""
echo -e "${YELLOW}Step 6: Installing Python dependencies...${NC}"
poetry install --with realsense

echo -e "${GREEN}✓ Python dependencies installed${NC}"

# Test camera connection
echo ""
echo -e "${YELLOW}Step 7: Testing RealSense camera connection...${NC}"

if poetry run python -c "import pyrealsense2 as rs; ctx = rs.context(); devices = ctx.query_devices(); print(f'Found {len(devices)} RealSense device(s)'); exit(0 if len(devices) > 0 else 1)" 2>/dev/null; then
    echo -e "${GREEN}✓ RealSense camera detected successfully${NC}"
else
    echo -e "${YELLOW}⚠ No RealSense camera detected. Please connect a camera and verify USB connection.${NC}"
    echo "You can test the camera later with: realsense-viewer"
fi

# Performance recommendations
echo ""
echo -e "${YELLOW}Step 8: Performance optimization recommendations...${NC}"
echo ""
echo "For best performance, run these commands (requires sudo):"
echo "  sudo nvpmodel -m 0      # Set maximum performance mode"
echo "  sudo jetson_clocks      # Enable maximum clock speeds"
echo ""
echo "Install jetson-stats for monitoring:"
echo "  sudo -H pip3 install -U jetson-stats"
echo "  jtop                    # Run monitoring tool"
echo ""

# Final instructions
echo ""
echo -e "${GREEN}=========================================="
echo "Setup Complete!"
echo "==========================================${NC}"
echo ""
echo "To start the Vision Console dashboard:"
echo "  cd $(pwd)"
echo "  poetry run vision-console run"
echo ""
echo "The dashboard will be available at:"
echo "  http://localhost:8080"
echo "  http://$(hostname -I | awk '{print $1}'):8080"
echo ""
echo "Additional commands:"
echo "  poetry run vision-console run --sim     # Run with simulated camera"
echo "  poetry run vision-console record        # Start recording session"
echo "  poetry run vision-console --help        # Show all commands"
echo ""
echo "Documentation:"
echo "  See JETSON_SETUP.md for detailed configuration options"
echo ""

# Check if group changes require logout
if ! groups | grep -q video; then
    echo -e "${YELLOW}⚠ Important: Logout and login again for USB permissions to take effect.${NC}"
    echo ""
fi

echo -e "${GREEN}Happy developing!${NC}"
