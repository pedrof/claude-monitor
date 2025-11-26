# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Claude Monitor is a Linux daemon that monitors Claude API token usage and automatically switches Claude Code between Anthropic and AWS Bedrock providers when rate limits are reached. It uses Test-Driven Development with **no mocks** - all tests use real file I/O, HTTP servers, and system operations.

## Development Setup

```bash
# Setup development environment with uv (recommended)
uv venv
source .venv/bin/activate
uv pip install -e ".[dev]"

# Or with pip
python -m venv venv
source venv/bin/activate
pip install -e ".[dev]"
```

## Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=claude_monitor --cov-report=term-missing

# Run specific test file
pytest tests/test_config.py -v

# Run single test
pytest tests/test_config.py::test_load_valid_config -v
```

**Important**: This project uses TDD with real I/O - no mocks. When writing tests:
- Use temporary files/directories for file operations
- Use real HTTP servers (see `test_monitor.py` for examples)
- Test actual signal handling and state management
- Verify atomic file operations work correctly

## Core Architecture

The daemon follows a layered architecture with clear separation of concerns:

### Layer 1: Configuration & Core Services
- **config.py**: YAML parser with validation, expands paths, provides typed accessors
- **monitor.py**: Anthropic Usage API client with retry logic and exponential backoff
- **switcher.py**: Atomic configuration file updates using temp file + rename pattern

### Layer 2: Business Logic
- **daemon.py**: Main orchestration loop that coordinates the three core services:
  1. Polls `monitor.fetch_usage()` every 60s (configurable)
  2. Checks thresholds via `monitor.is_threshold_exceeded()`
  3. Switches providers via `switcher.perform_switch()` with automatic backup
  4. Detects usage resets and auto-restores to primary service
  5. Handles graceful shutdown via SIGTERM/SIGINT signals

### Layer 3: User Interface
- **cli.py**: CLI with subcommands (start, status, check, switch, backups)
- **notifier.py**: Desktop notifications via notify-send and email alerts

### Critical Design Patterns

**Atomic Config Updates**: The switcher module uses a temp file + atomic rename pattern to prevent corruption:
```python
# Write to temp file → fsync → rename (atomic)
temp_fd, temp_path = tempfile.mkstemp(dir=config_dir)
os.fdopen(temp_fd, 'w').write(data)
os.replace(temp_path, config_path)  # Atomic on POSIX
```

**State Management**: The daemon tracks `_last_usage` to detect:
- Billing period resets (usage drops >50%)
- When to restore to primary service
- Prevents redundant switches

**Error Recovery**: All operations support rollback:
- Config backups created before every switch
- Failed switches automatically rollback to backup
- Retry logic with exponential backoff for API calls

## Testing Philosophy

When adding new features:

1. **Write tests first** - This is a TDD project
2. **Use real I/O** - No mocks allowed. Examples:
   - File operations: Use `tempfile.NamedTemporaryFile` and `tempfile.TemporaryDirectory`
   - HTTP APIs: Create real `HTTPServer` instances (see `MockAnthropicAPIHandler` in test_monitor.py)
   - System signals: Test actual signal handlers
3. **Test atomicity** - Verify files are never partially written
4. **Test error paths** - Network failures, permission errors, invalid JSON, etc.

## Package Management

This project uses modern Python packaging:
- **Source of truth**: `pyproject.toml` (PEP 621)
- **Build backend**: hatchling
- **Package manager**: uv (recommended) or pip
- **Legacy compatibility**: `setup.py` and `requirements.txt` maintained for backwards compatibility

## CLI Entry Point

The `claude-monitor` command is registered in `pyproject.toml`:
```toml
[project.scripts]
claude-monitor = "claude_monitor.cli:main"
```

## Configuration File Location

Production: `/etc/claude-monitor/config.yaml`
Development: Use `--config` flag to point to test config

The config must include:
- `anthropic`: API credentials
- `bedrock`: AWS credentials and model
- `thresholds`: `switch_threshold` and `restore_threshold` (percentages)
- `claude_code_config`: Path to `~/.claude/settings.json`

## Critical Files to Preserve

- `~/.claude/settings.json` - Claude Code's config (this gets modified atomically)
- `~/.claude/backups/` - Automatic backups created before each switch
- `/var/log/claude-monitor.log` - Daemon logs

## Common Development Workflows

**Testing a new threshold algorithm:**
```bash
# Modify daemon.py::_check_and_switch()
# Add test in tests/test_daemon.py
pytest tests/test_daemon.py::test_new_threshold_logic -v
```

**Testing atomic file operations:**
```bash
# All switcher operations must be atomic
# See tests/test_switcher.py::test_atomic_write for pattern
pytest tests/test_switcher.py -v
```

**Adding a new config field:**
1. Update `config/claude-switcher.yaml.example`
2. Add to `Config.REQUIRED_*_FIELDS` in `config.py`
3. Add validation in `Config._validate()`
4. Write test in `tests/test_config.py`

## System Integration

**Systemd service**: `config/systemd/claude-monitor.service`
**Log rotation**: `config/logrotate.d/claude-monitor`
**Installation**: `scripts/install.sh` (uses uv if available, falls back to pip)

## Anthropic Usage API

The monitor expects this response format:
```json
{
  "usage": {
    "input_tokens": 5000,
    "output_tokens": 3000,
    "total_tokens": 8000
  },
  "limits": {
    "input_tokens": 100000,
    "output_tokens": 50000,
    "total_tokens": 150000
  }
}
```

**Note**: The actual Anthropic API endpoint structure may differ - verify with current API documentation when implementing.
