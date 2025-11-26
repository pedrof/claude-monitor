# Claude Monitor

A Linux daemon that monitors Claude API token usage and automatically switches Claude Code between Anthropic and AWS Bedrock when rate limits are reached.

## Features

- **Automatic Provider Switching**: Monitors token usage and switches to AWS Bedrock when Anthropic limits are approached
- **Automatic Restoration**: Switches back to Anthropic when usage resets or drops below threshold
- **Test-Driven Development**: Comprehensive test suite with no mocks, using real file I/O and HTTP servers
- **Atomic Configuration Updates**: Safe config file modifications with automatic rollback on failure
- **Desktop Notifications**: Get notified when provider switches occur
- **Systemd Integration**: Runs as a proper Linux daemon with automatic restart
- **CLI Commands**: Check status, manually switch providers, manage backups
- **Log Rotation**: Automatic log rotation via logrotate
- **Secure**: Credentials stored in protected config files

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Claude Monitor Daemon                   │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│  ┌─────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │   Config    │  │   Monitor    │  │   Switcher   │       │
│  │   Parser    │  │   (Usage     │  │   (Atomic    │       │
│  │   (YAML)    │  │   API)       │  │   Updates)   │       │
│  └─────────────┘  └──────────────┘  └──────────────┘       │
│         │                 │                  │               │
│         └─────────────────┴──────────────────┘               │
│                           │                                  │
│                  ┌────────▼─────────┐                       │
│                  │  Decision Engine  │                       │
│                  │  (Threshold Check)│                       │
│                  └────────┬─────────┘                       │
│                           │                                  │
│         ┌─────────────────┴─────────────────┐               │
│         ▼                                     ▼               │
│  ┌─────────────┐                      ┌─────────────┐       │
│  │  Notifier   │                      │     CLI     │       │
│  │  (Desktop)  │                      │  Interface  │       │
│  └─────────────┘                      └─────────────┘       │
└─────────────────────────────────────────────────────────────┘
         │                                        │
         ▼                                        ▼
  ~/.claude/settings.json                  User Commands
```

## Requirements

- Python 3.8+
- Linux (tested on Ubuntu/Debian)
- `uv` for package management (recommended) or `pip`
- `notify-send` for desktop notifications (optional)
- Anthropic API key
- AWS Bedrock credentials (optional, for automatic switching)

### Installing uv

If you don't have `uv` installed:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

## Installation

### Quick Install (Production)

```bash
# Clone the repository
git clone <repository-url>
cd switcher

# Run installation script (requires root)
# This uses uv if available, falls back to pip
sudo ./scripts/install.sh
```

### Development Installation

```bash
# Install with uv (recommended - modern Python packaging)
uv venv
source .venv/bin/activate  # or: .venv/bin/activate on Linux
uv pip install -e ".[dev]"

# Or with pip (traditional approach)
python -m venv venv
source venv/bin/activate
pip install -e ".[dev]"
```

> **Note**: This project uses modern Python packaging with `pyproject.toml` (PEP 621). The `setup.py` and `requirements.txt` files are included for backwards compatibility but `pyproject.toml` is the source of truth.

## Configuration

Edit `/etc/claude-monitor/config.yaml`:

```yaml
# Primary service (anthropic or bedrock)
primary_service: anthropic

# Check interval in seconds
check_interval: 60

# Thresholds (percentage)
thresholds:
  switch_threshold: 90    # Switch to backup at 90%
  restore_threshold: 50   # Restore to primary below 50%

# Anthropic API credentials
anthropic:
  api_key: "your-anthropic-api-key"
  api_base: "https://api.anthropic.com"

# AWS Bedrock credentials
bedrock:
  aws_access_key_id: "your-aws-access-key"
  aws_secret_access_key: "your-aws-secret-key"
  aws_region: "us-east-1"
  model: "anthropic.claude-3-5-sonnet-20241022-v2:0"

# Claude Code config file location
claude_code_config: "~/.claude/settings.json"

# Logging
logging:
  log_file: "/var/log/claude-monitor.log"
  log_level: "INFO"

# Notifications
notifications:
  desktop: true
  email:
    enabled: false

# Behavior
behavior:
  auto_restore: true
  verify_switch: true
  max_retries: 3
  retry_backoff: 2
```

## Usage

### Start the Daemon

```bash
# Start as systemd service
sudo systemctl start claude-monitor

# Enable auto-start on boot
sudo systemctl enable claude-monitor

# Check status
sudo systemctl status claude-monitor

# View logs
sudo journalctl -u claude-monitor -f
# or
tail -f /var/log/claude-monitor.log
```

### CLI Commands

```bash
# Check current status
claude-monitor status

# Check API usage
claude-monitor check

# Manually switch provider
claude-monitor switch anthropic
claude-monitor switch bedrock

# Dry run (preview changes)
claude-monitor switch bedrock --dry-run

# List backups
claude-monitor backups

# Restore from backup
claude-monitor backups --restore 0
```

### Testing

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=claude_monitor --cov-report=html

# Run specific test module
pytest tests/test_config.py -v
```

## How It Works

1. **Monitoring**: Every 60 seconds (configurable), the daemon queries the Anthropic Usage API to check token consumption

2. **Threshold Detection**: When usage reaches 90% (configurable) of your token limit:
   - Creates a backup of `~/.claude/settings.json`
   - Atomically updates the config to use AWS Bedrock
   - Sends a desktop notification

3. **Automatic Restoration**: When usage drops below 50% (configurable) or a new billing period begins:
   - Switches back to Anthropic API
   - Creates a backup before switching

4. **Safety Features**:
   - Atomic file updates (temp file + rename)
   - Automatic rollback on failure
   - Configuration backups with timestamps
   - Prevents redundant switches
   - Retry logic with exponential backoff

## Project Structure

```
switcher/
├── src/claude_monitor/
│   ├── __init__.py
│   ├── config.py          # YAML configuration parser
│   ├── monitor.py         # Anthropic Usage API client
│   ├── switcher.py        # Config file switcher
│   ├── daemon.py          # Main daemon loop
│   ├── notifier.py        # Desktop notifications
│   └── cli.py             # Command-line interface
├── tests/                 # Test suite (TDD, no mocks)
│   ├── test_config.py
│   ├── test_monitor.py
│   ├── test_switcher.py
│   └── test_daemon.py
├── config/
│   ├── claude-switcher.yaml.example
│   ├── systemd/claude-monitor.service
│   └── logrotate.d/claude-monitor
├── scripts/
│   ├── install.sh         # Installation script
│   └── uninstall.sh       # Uninstallation script
├── pyproject.toml         # Modern Python packaging (PEP 621)
├── setup.py               # Legacy compatibility
├── requirements.txt       # Legacy compatibility
└── README.md
```

## Development

Built using **Test-Driven Development** with real I/O operations (no mocks):

- **Config tests**: Real YAML file parsing with temporary files
- **Monitor tests**: Real HTTP server for API simulation
- **Switcher tests**: Real JSON file manipulation with atomic updates
- **Daemon tests**: Real signal handling and state management

### Running Tests

```bash
# Install dev dependencies
uv pip install -e ".[dev]"

# Run tests
pytest tests/ -v

# Run with coverage
pytest --cov=claude_monitor --cov-report=term-missing
```

## Troubleshooting

### Daemon won't start

```bash
# Check systemd status
sudo systemctl status claude-monitor

# Check logs
sudo journalctl -u claude-monitor -n 50

# Verify configuration
claude-monitor -c /etc/claude-monitor/config.yaml status
```

### Desktop notifications not working

```bash
# Install libnotify
sudo apt-get install libnotify-bin

# Test notify-send
notify-send "Test" "This is a test"
```

### Permission errors

```bash
# Ensure log file is writable
sudo touch /var/log/claude-monitor.log
sudo chmod 640 /var/log/claude-monitor.log

# Ensure config is readable
sudo chmod 600 /etc/claude-monitor/config.yaml
```

## Uninstallation

```bash
sudo ./scripts/uninstall.sh
```

This will:
- Stop and disable the systemd service
- Remove systemd service file
- Remove logrotate configuration
- Prompt before removing config and logs
- Uninstall the Python package

## Security Considerations

- API keys are stored in `/etc/claude-monitor/config.yaml` with 600 permissions
- The daemon runs as root to access system configs (can be changed)
- Log rotation prevents disk space issues
- Atomic config updates prevent corruption
- Automatic backups allow rollback

## License

[Your License Here]

## Contributing

Contributions welcome! Please:
1. Write tests first (TDD)
2. Avoid mocks - use real file I/O and test servers
3. Follow the existing code style
4. Update documentation

## Acknowledgments

Built for Claude Code users who need seamless provider switching when hitting API limits.
