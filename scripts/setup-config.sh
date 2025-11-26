#!/bin/bash
# Quick configuration setup for Claude Monitor

echo "Claude Monitor - Configuration Setup"
echo "===================================="
echo

# Check if config already exists
if [ -f "config/claude-switcher.yaml" ]; then
    echo "Config file already exists at: config/claude-switcher.yaml"
    read -p "Do you want to edit it? [y/N] " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        ${EDITOR:-nano} config/claude-switcher.yaml
    fi
    exit 0
fi

# Copy example config
echo "Creating config from example..."
cp config/claude-switcher.yaml.example config/claude-switcher.yaml

echo
echo "Please provide your API credentials:"
echo

# Get Anthropic API key
read -p "Anthropic API Key (from https://console.anthropic.com/): " ANTHROPIC_KEY
if [ ! -z "$ANTHROPIC_KEY" ]; then
    sed -i "s/YOUR_ANTHROPIC_API_KEY/$ANTHROPIC_KEY/" config/claude-switcher.yaml
    echo "✓ Anthropic API key configured"
fi

# Ask about AWS Bedrock
echo
read -p "Do you want to configure AWS Bedrock? [y/N] " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    read -p "AWS Access Key ID: " AWS_KEY
    read -p "AWS Secret Access Key: " AWS_SECRET
    read -p "AWS Region [us-east-1]: " AWS_REGION
    AWS_REGION=${AWS_REGION:-us-east-1}

    if [ ! -z "$AWS_KEY" ]; then
        sed -i "s/YOUR_AWS_ACCESS_KEY/$AWS_KEY/" config/claude-switcher.yaml
        echo "✓ AWS Access Key configured"
    fi
    if [ ! -z "$AWS_SECRET" ]; then
        sed -i "s/YOUR_AWS_SECRET_KEY/$AWS_SECRET/" config/claude-switcher.yaml
        echo "✓ AWS Secret Key configured"
    fi
    sed -i "s/us-east-1/$AWS_REGION/" config/claude-switcher.yaml
    echo "✓ AWS region set to $AWS_REGION"
fi

# Set up local development settings
echo
echo "Setting up for local development..."
sed -i 's|/var/log/claude-monitor.log|./logs/claude-monitor.log|' config/claude-switcher.yaml
sed -i 's/log_level: "INFO"/log_level: "DEBUG"/' config/claude-switcher.yaml

# Create logs directory
mkdir -p logs

echo
echo "✓ Configuration complete!"
echo
echo "Configuration file: config/claude-switcher.yaml"
echo "You can edit it manually with: nano config/claude-switcher.yaml"
echo
echo "Next steps:"
echo "  1. Test the config: claude-monitor --config config/claude-switcher.yaml status"
echo "  2. Check usage: claude-monitor --config config/claude-switcher.yaml check"
echo "  3. Run daemon: claude-monitor --config config/claude-switcher.yaml start --foreground"
