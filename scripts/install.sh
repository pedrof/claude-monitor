#!/bin/bash
# Installation script for Claude Monitor

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
CONFIG_DIR="/etc/claude-monitor"
LOG_DIR="/var/log"
SYSTEMD_DIR="/etc/systemd/system"
LOGROTATE_DIR="/etc/logrotate.d"

echo -e "${GREEN}Claude Monitor Installation${NC}"
echo "========================================"

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo -e "${RED}Error: This script must be run as root${NC}"
    exit 1
fi

# Check for Python 3
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}Error: Python 3 is required but not installed${NC}"
    exit 1
fi

echo "Python version: $(python3 --version)"

# Check for uv (optional, but recommended)
if command -v uv &> /dev/null; then
    echo "uv found: $(uv --version)"
    USE_UV=true
else
    echo -e "${YELLOW}Warning: uv not found, falling back to pip${NC}"
    echo "Tip: Install uv with: curl -LsSf https://astral.sh/uv/install.sh | sh"
    USE_UV=false
fi

# Install package
echo
echo "Installing Claude Monitor package..."
if [ "$USE_UV" = true ]; then
    # Install with uv (system-wide)
    uv pip install --system .
else
    # Fallback to pip
    pip3 install .
fi

# Create configuration directory
echo "Creating configuration directory: $CONFIG_DIR"
mkdir -p "$CONFIG_DIR"

# Copy example configuration if config doesn't exist
if [ ! -f "$CONFIG_DIR/config.yaml" ]; then
    echo "Installing example configuration..."
    cp config/claude-switcher.yaml.example "$CONFIG_DIR/config.yaml"
    chmod 600 "$CONFIG_DIR/config.yaml"
    echo -e "${YELLOW}⚠ Please edit $CONFIG_DIR/config.yaml with your API credentials${NC}"
else
    echo "Configuration file already exists, skipping..."
fi

# Create log file
echo "Creating log file..."
touch "$LOG_DIR/claude-monitor.log"
chmod 640 "$LOG_DIR/claude-monitor.log"

# Install systemd service
echo "Installing systemd service..."
cp config/systemd/claude-monitor.service "$SYSTEMD_DIR/"
chmod 644 "$SYSTEMD_DIR/claude-monitor.service"

# Install logrotate configuration
echo "Installing logrotate configuration..."
cp config/logrotate.d/claude-monitor "$LOGROTATE_DIR/"
chmod 644 "$LOGROTATE_DIR/claude-monitor"

# Reload systemd
echo "Reloading systemd..."
systemctl daemon-reload

echo
echo -e "${GREEN}Installation completed successfully!${NC}"
echo
echo "Next steps:"
echo "  1. Edit configuration: nano $CONFIG_DIR/config.yaml"
echo "  2. Add your API credentials (Anthropic and AWS Bedrock)"
echo "  3. Start the service: systemctl start claude-monitor"
echo "  4. Enable auto-start: systemctl enable claude-monitor"
echo "  5. Check status: systemctl status claude-monitor"
echo
echo "CLI usage:"
echo "  claude-monitor status    # Check current status"
echo "  claude-monitor check     # Check API usage"
echo "  claude-monitor switch    # Manually switch providers"
echo "  claude-monitor backups   # List/restore backups"
echo
echo "Logs: tail -f $LOG_DIR/claude-monitor.log"
