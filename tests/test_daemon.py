"""Tests for daemon functionality."""

import os
import json
import signal
import tempfile
import time
from pathlib import Path
from threading import Thread
import pytest


def create_test_config(config_path: str, claude_config_path: str) -> None:
    """Helper to create a test configuration file."""
    config_content = f"""
primary_service: anthropic
check_interval: 1
thresholds:
  switch_threshold: 90
  restore_threshold: 50
anthropic:
  api_key: "test-anthropic-key"
  api_base: "http://localhost:8899"
bedrock:
  aws_access_key_id: "test-aws-key"
  aws_secret_access_key: "test-aws-secret"
  aws_region: "us-east-1"
  model: "test-model"
claude_code_config: "{claude_config_path}"
logging:
  log_file: "/tmp/claude-monitor-test.log"
  log_level: "DEBUG"
notifications:
  desktop: false
behavior:
  auto_restore: true
  verify_switch: false
  max_retries: 1
  retry_backoff: 0.1
"""

    with open(config_path, 'w') as f:
        f.write(config_content)


def create_test_claude_config(claude_config_path: str) -> None:
    """Helper to create a test Claude Code configuration."""
    config_data = {
        "apiProvider": "anthropic",
        "anthropicApiKey": "test-key"
    }

    os.makedirs(os.path.dirname(claude_config_path), exist_ok=True)

    with open(claude_config_path, 'w') as f:
        json.dump(config_data, f)


def test_daemon_initialization():
    """Test daemon initialization with valid configuration."""
    from claude_monitor.daemon import ClaudeMonitorDaemon

    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = os.path.join(tmpdir, "config.yaml")
        claude_config_path = os.path.join(tmpdir, "settings.json")

        create_test_config(config_path, claude_config_path)
        create_test_claude_config(claude_config_path)

        daemon = ClaudeMonitorDaemon(config_path)

        assert daemon.config is not None
        assert daemon.monitor is not None
        assert daemon.switcher is not None
        assert daemon.is_running is False


def test_daemon_state_tracking():
    """Test that daemon tracks current state correctly."""
    from claude_monitor.daemon import ClaudeMonitorDaemon

    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = os.path.join(tmpdir, "config.yaml")
        claude_config_path = os.path.join(tmpdir, "settings.json")

        create_test_config(config_path, claude_config_path)
        create_test_claude_config(claude_config_path)

        daemon = ClaudeMonitorDaemon(config_path)

        # Initial state
        assert daemon.get_current_provider() == "anthropic"

        # State should update after switch
        daemon._perform_switch_to_bedrock()
        assert daemon.get_current_provider() == "bedrock"


def test_daemon_check_and_switch():
    """Test threshold checking and switching logic."""
    from claude_monitor.daemon import ClaudeMonitorDaemon

    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = os.path.join(tmpdir, "config.yaml")
        claude_config_path = os.path.join(tmpdir, "settings.json")

        create_test_config(config_path, claude_config_path)
        create_test_claude_config(claude_config_path)

        daemon = ClaudeMonitorDaemon(config_path)

        # Simulate high usage
        high_usage = {
            "usage": {"total_tokens": 140000},
            "limits": {"total_tokens": 150000}
        }

        # Should trigger switch to bedrock
        daemon._check_and_switch(high_usage)

        assert daemon.get_current_provider() == "bedrock"


def test_daemon_restore_on_reset():
    """Test automatic restore when usage resets."""
    from claude_monitor.daemon import ClaudeMonitorDaemon

    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = os.path.join(tmpdir, "config.yaml")
        claude_config_path = os.path.join(tmpdir, "settings.json")

        create_test_config(config_path, claude_config_path)
        create_test_claude_config(claude_config_path)

        daemon = ClaudeMonitorDaemon(config_path)

        # Switch to bedrock first
        daemon._perform_switch_to_bedrock()
        assert daemon.get_current_provider() == "bedrock"

        # Simulate low usage (after reset)
        low_usage = {
            "usage": {"total_tokens": 5000},
            "limits": {"total_tokens": 150000}
        }

        # Should restore to anthropic
        daemon._check_and_restore(low_usage)

        assert daemon.get_current_provider() == "anthropic"


def test_daemon_shutdown_flag():
    """Test that shutdown flag stops daemon loop."""
    from claude_monitor.daemon import ClaudeMonitorDaemon

    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = os.path.join(tmpdir, "config.yaml")
        claude_config_path = os.path.join(tmpdir, "settings.json")

        create_test_config(config_path, claude_config_path)
        create_test_claude_config(claude_config_path)

        daemon = ClaudeMonitorDaemon(config_path)

        assert daemon.is_running is False

        # Set running flag
        daemon.is_running = True
        assert daemon.is_running is True

        # Trigger shutdown
        daemon.shutdown()
        assert daemon.is_running is False


def test_daemon_signal_handlers():
    """Test that daemon registers signal handlers."""
    from claude_monitor.daemon import ClaudeMonitorDaemon

    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = os.path.join(tmpdir, "config.yaml")
        claude_config_path = os.path.join(tmpdir, "settings.json")

        create_test_config(config_path, claude_config_path)
        create_test_claude_config(claude_config_path)

        daemon = ClaudeMonitorDaemon(config_path)

        # Setup signal handlers
        daemon.setup_signal_handlers()

        # Verify handlers are set (they should not be default)
        # Note: This is a basic test - full signal testing requires subprocess
        assert signal.getsignal(signal.SIGTERM) != signal.SIG_DFL
        assert signal.getsignal(signal.SIGINT) != signal.SIG_DFL


def test_daemon_no_switch_below_threshold():
    """Test that daemon doesn't switch when below threshold."""
    from claude_monitor.daemon import ClaudeMonitorDaemon

    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = os.path.join(tmpdir, "config.yaml")
        claude_config_path = os.path.join(tmpdir, "settings.json")

        create_test_config(config_path, claude_config_path)
        create_test_claude_config(claude_config_path)

        daemon = ClaudeMonitorDaemon(config_path)

        # Simulate low usage
        low_usage = {
            "usage": {"total_tokens": 10000},
            "limits": {"total_tokens": 150000}
        }

        initial_provider = daemon.get_current_provider()

        # Should NOT trigger switch
        daemon._check_and_switch(low_usage)

        assert daemon.get_current_provider() == initial_provider


def test_daemon_no_restore_if_not_auto():
    """Test that daemon doesn't auto-restore if disabled in config."""
    from claude_monitor.daemon import ClaudeMonitorDaemon
    import yaml

    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = os.path.join(tmpdir, "config.yaml")
        claude_config_path = os.path.join(tmpdir, "settings.json")

        create_test_config(config_path, claude_config_path)

        # Modify config to disable auto_restore
        with open(config_path, 'r') as f:
            config_data = yaml.safe_load(f)

        config_data['behavior']['auto_restore'] = False

        with open(config_path, 'w') as f:
            yaml.dump(config_data, f)

        create_test_claude_config(claude_config_path)

        daemon = ClaudeMonitorDaemon(config_path)

        # Switch to bedrock
        daemon._perform_switch_to_bedrock()
        assert daemon.get_current_provider() == "bedrock"

        # Try to restore
        low_usage = {
            "usage": {"total_tokens": 5000},
            "limits": {"total_tokens": 150000}
        }

        daemon._check_and_restore(low_usage)

        # Should still be on bedrock (no auto-restore)
        assert daemon.get_current_provider() == "bedrock"


def test_get_status():
    """Test getting daemon status information."""
    from claude_monitor.daemon import ClaudeMonitorDaemon

    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = os.path.join(tmpdir, "config.yaml")
        claude_config_path = os.path.join(tmpdir, "settings.json")

        create_test_config(config_path, claude_config_path)
        create_test_claude_config(claude_config_path)

        daemon = ClaudeMonitorDaemon(config_path)

        status = daemon.get_status()

        assert "current_provider" in status
        assert "is_running" in status
        assert "primary_service" in status
        assert status["current_provider"] == "anthropic"
        assert status["is_running"] is False
        assert status["primary_service"] == "anthropic"


def test_daemon_prevents_redundant_switch():
    """Test that daemon doesn't switch if already on target provider."""
    from claude_monitor.daemon import ClaudeMonitorDaemon

    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = os.path.join(tmpdir, "config.yaml")
        claude_config_path = os.path.join(tmpdir, "settings.json")

        create_test_config(config_path, claude_config_path)

        # Start with bedrock config
        config_data = {
            "apiProvider": "bedrock",
            "awsAccessKeyId": "test-key",
            "awsSecretAccessKey": "test-secret",
            "awsRegion": "us-east-1",
            "bedrockModel": "test-model"
        }

        os.makedirs(os.path.dirname(claude_config_path), exist_ok=True)

        with open(claude_config_path, 'w') as f:
            json.dump(config_data, f)

        daemon = ClaudeMonitorDaemon(config_path)

        assert daemon.get_current_provider() == "bedrock"

        # Try to switch to bedrock again (should be no-op)
        daemon._perform_switch_to_bedrock()

        # Should still be bedrock (no redundant switch)
        assert daemon.get_current_provider() == "bedrock"
