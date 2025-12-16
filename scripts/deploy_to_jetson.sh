#!/bin/bash
# Deploy Vision Console to a remote Jetson device

set -e

# Configuration
JETSON_USER="${JETSON_USER:-jetson}"
JETSON_HOST="${1}"
REMOTE_DIR="${REMOTE_DIR:-~/vision-console}"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Check if host provided
if [ -z "$JETSON_HOST" ]; then
    echo -e "${RED}Error: Jetson hostname or IP address required${NC}"
    echo "Usage: $0 <jetson-host> [options]"
    echo ""
    echo "Example:"
    echo "  $0 jetson.local"
    echo "  $0 192.168.1.100"
    echo ""
    echo "Environment variables:"
    echo "  JETSON_USER=jetson    # SSH username (default: jetson)"
    echo "  REMOTE_DIR=~/vision-console  # Installation directory"
    exit 1
fi

echo -e "${GREEN}================================${NC}"
echo -e "${GREEN}Vision Console - Jetson Deploy${NC}"
echo -e "${GREEN}================================${NC}"
echo ""
echo "Target: $JETSON_USER@$JETSON_HOST"
echo "Remote directory: $REMOTE_DIR"
echo ""

# Test SSH connection
echo -e "${YELLOW}Testing SSH connection...${NC}"
if ! ssh -o ConnectTimeout=5 "$JETSON_USER@$JETSON_HOST" "echo 'Connection successful'" 2>/dev/null; then
    echo -e "${RED}Error: Cannot connect to $JETSON_HOST${NC}"
    echo "Please ensure:"
    echo "1. Jetson is powered on and connected to network"
    echo "2. SSH is enabled on the Jetson"
    echo "3. You can connect with: ssh $JETSON_USER@$JETSON_HOST"
    exit 1
fi
echo -e "${GREEN}✓ SSH connection successful${NC}"

# Create remote directory
echo ""
echo -e "${YELLOW}Creating remote directory...${NC}"
ssh "$JETSON_USER@$JETSON_HOST" "mkdir -p $REMOTE_DIR"
echo -e "${GREEN}✓ Remote directory ready${NC}"

# Sync code to Jetson (excluding build artifacts and venv)
echo ""
echo -e "${YELLOW}Syncing code to Jetson...${NC}"
rsync -avz --exclude='.git' \
           --exclude='.venv' \
           --exclude='__pycache__' \
           --exclude='*.pyc' \
           --exclude='.pytest_cache' \
           --exclude='data/*.bag' \
           --exclude='build' \
           --exclude='dist' \
           --exclude='.DS_Store' \
           --exclude='librealsense*' \
           ./ "$JETSON_USER@$JETSON_HOST:$REMOTE_DIR/"

echo -e "${GREEN}✓ Code synced${NC}"

# Run setup script on Jetson
echo ""
echo -e "${YELLOW}Running setup on Jetson...${NC}"
ssh "$JETSON_USER@$JETSON_HOST" "cd $REMOTE_DIR && chmod +x scripts/setup_jetson.sh && ./scripts/setup_jetson.sh"

echo ""
echo -e "${GREEN}================================${NC}"
echo -e "${GREEN}Deployment Complete!${NC}"
echo -e "${GREEN}================================${NC}"
echo ""
echo "Connect to your Jetson and start the application:"
echo "  ssh $JETSON_USER@$JETSON_HOST"
echo "  cd $REMOTE_DIR"
echo "  poetry run vision-console run"
echo ""
echo "Or start it remotely:"
echo "  ssh $JETSON_USER@$JETSON_HOST 'cd $REMOTE_DIR && poetry run vision-console run'"
echo ""
echo "The dashboard will be available at:"
echo "  http://$JETSON_HOST:8080"
echo ""
