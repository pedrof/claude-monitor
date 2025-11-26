#!/bin/bash
# Uninstallation script for Claude Monitor

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
CONFIG_DIR="/etc/claude-monitor"
LOG_FILE="/var/log/claude-monitor.log"
SYSTEMD_SERVICE="/etc/systemd/system/claude-monitor.service"
LOGROTATE_CONFIG="/etc/logrotate.d/claude-monitor"

echo -e "${YELLOW}Claude Monitor Uninstallation${NC}"
echo "========================================"

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo -e "${RED}Error: This script must be run as root${NC}"
    exit 1
fi

# Stop and disable service if running
if systemctl is-active --quiet claude-monitor; then
    echo "Stopping claude-monitor service..."
    systemctl stop claude-monitor
fi

if systemctl is-enabled --quiet claude-monitor 2>/dev/null; then
    echo "Disabling claude-monitor service..."
    systemctl disable claude-monitor
fi

# Remove systemd service
if [ -f "$SYSTEMD_SERVICE" ]; then
    echo "Removing systemd service..."
    rm "$SYSTEMD_SERVICE"
    systemctl daemon-reload
fi

# Remove logrotate configuration
if [ -f "$LOGROTATE_CONFIG" ]; then
    echo "Removing logrotate configuration..."
    rm "$LOGROTATE_CONFIG"
fi

# Ask before removing configuration
if [ -d "$CONFIG_DIR" ]; then
    read -p "Remove configuration directory $CONFIG_DIR? [y/N] " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "Removing configuration directory..."
        rm -rf "$CONFIG_DIR"
    else
        echo "Keeping configuration directory"
    fi
fi

# Ask before removing log file
if [ -f "$LOG_FILE" ]; then
    read -p "Remove log file $LOG_FILE? [y/N] " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "Removing log file..."
        rm "$LOG_FILE"
    else
        echo "Keeping log file"
    fi
fi

# Uninstall Python package
echo "Uninstalling Python package..."
if command -v uv &> /dev/null; then
    uv pip uninstall --system -y claude-monitor 2>/dev/null || true
else
    pip3 uninstall -y claude-monitor || true
fi

echo
echo -e "${GREEN}Uninstallation completed!${NC}"
