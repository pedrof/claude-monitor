"""Tests for configuration switching."""

import os
import json
import tempfile
import shutil
from pathlib import Path
import pytest


def test_read_claude_config():
    """Test reading Claude Code configuration file."""
    from claude_monitor.switcher import ConfigSwitcher

    # Create a temporary config file
    config_data = {
        "apiProvider": "anthropic",
        "anthropicApiKey": "sk-test-key",
        "other_setting": "value"
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(config_data, f)
        config_path = f.name

    try:
        switcher = ConfigSwitcher(config_path)
        current_config = switcher.read_config()

        assert current_config["apiProvider"] == "anthropic"
        assert current_config["anthropicApiKey"] == "sk-test-key"
        assert current_config["other_setting"] == "value"
    finally:
        os.unlink(config_path)


def test_backup_config():
    """Test backing up current configuration."""
    from claude_monitor.switcher import ConfigSwitcher

    config_data = {
        "apiProvider": "anthropic",
        "anthropicApiKey": "sk-test-key"
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(config_data, f)
        config_path = f.name

    try:
        switcher = ConfigSwitcher(config_path)
        backup_path = switcher.backup_config()

        # Verify backup exists
        assert os.path.exists(backup_path)

        # Verify backup content matches original
        with open(backup_path, 'r') as f:
            backup_data = json.load(f)

        assert backup_data == config_data

        # Clean up backup
        os.unlink(backup_path)
    finally:
        os.unlink(config_path)


def test_switch_to_bedrock():
    """Test switching configuration to AWS Bedrock."""
    from claude_monitor.switcher import ConfigSwitcher

    config_data = {
        "apiProvider": "anthropic",
        "anthropicApiKey": "sk-test-key"
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(config_data, f)
        config_path = f.name

    try:
        switcher = ConfigSwitcher(config_path)

        bedrock_config = {
            "aws_access_key_id": "AKIATEST123",
            "aws_secret_access_key": "secret123",
            "aws_region": "us-east-1",
            "model": "anthropic.claude-3-5-sonnet-20241022-v2:0"
        }

        switcher.switch_to_bedrock(bedrock_config)

        # Read the updated config
        new_config = switcher.read_config()

        assert new_config["apiProvider"] == "bedrock"
        assert new_config["awsAccessKeyId"] == "AKIATEST123"
        assert new_config["awsSecretAccessKey"] == "secret123"
        assert new_config["awsRegion"] == "us-east-1"
        assert new_config["bedrockModel"] == "anthropic.claude-3-5-sonnet-20241022-v2:0"

        # Original Anthropic key should be preserved
        assert "anthropicApiKey" in new_config
    finally:
        os.unlink(config_path)


def test_switch_to_anthropic():
    """Test switching configuration to Anthropic."""
    from claude_monitor.switcher import ConfigSwitcher

    config_data = {
        "apiProvider": "bedrock",
        "awsAccessKeyId": "AKIATEST123",
        "awsSecretAccessKey": "secret123",
        "awsRegion": "us-east-1",
        "bedrockModel": "test-model",
        "anthropicApiKey": "sk-test-key"
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(config_data, f)
        config_path = f.name

    try:
        switcher = ConfigSwitcher(config_path)

        anthropic_config = {
            "api_key": "sk-new-key",
            "api_base": "https://api.anthropic.com"
        }

        switcher.switch_to_anthropic(anthropic_config)

        # Read the updated config
        new_config = switcher.read_config()

        assert new_config["apiProvider"] == "anthropic"
        assert new_config["anthropicApiKey"] == "sk-new-key"

        # AWS credentials should be preserved
        assert "awsAccessKeyId" in new_config
    finally:
        os.unlink(config_path)


def test_atomic_write():
    """Test that config writes are atomic (using temp file + rename)."""
    from claude_monitor.switcher import ConfigSwitcher

    config_data = {
        "apiProvider": "anthropic",
        "anthropicApiKey": "sk-test-key"
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(config_data, f)
        config_path = f.name

    try:
        switcher = ConfigSwitcher(config_path)

        bedrock_config = {
            "aws_access_key_id": "AKIATEST123",
            "aws_secret_access_key": "secret123",
            "aws_region": "us-east-1",
            "model": "test-model"
        }

        # Perform switch
        switcher.switch_to_bedrock(bedrock_config)

        # Config file should always be valid JSON (no partial writes)
        with open(config_path, 'r') as f:
            data = json.load(f)  # Should not raise JSONDecodeError

        assert data["apiProvider"] == "bedrock"
    finally:
        os.unlink(config_path)


def test_rollback_on_error():
    """Test rollback to backup when switch fails."""
    from claude_monitor.switcher import ConfigSwitcher

    original_config = {
        "apiProvider": "anthropic",
        "anthropicApiKey": "sk-test-key"
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(original_config, f)
        config_path = f.name

    try:
        switcher = ConfigSwitcher(config_path)

        # Create backup
        backup_path = switcher.backup_config()

        try:
            # Try to write invalid config (simulate failure)
            # We'll test this by making the config path read-only after backup
            os.chmod(config_path, 0o444)

            bedrock_config = {
                "aws_access_key_id": "AKIATEST123",
                "aws_secret_access_key": "secret123",
                "aws_region": "us-east-1",
                "model": "test-model"
            }

            # This should fail due to permissions
            try:
                switcher.switch_to_bedrock(bedrock_config)
            except PermissionError:
                pass

            # Restore write permissions for rollback
            os.chmod(config_path, 0o644)

            # Now perform rollback
            switcher.rollback(backup_path)

            # Config should be restored to original
            restored_config = switcher.read_config()
            assert restored_config == original_config

        finally:
            os.chmod(config_path, 0o644)
            if os.path.exists(backup_path):
                os.unlink(backup_path)
    finally:
        os.unlink(config_path)


def test_get_current_provider():
    """Test detecting current API provider."""
    from claude_monitor.switcher import ConfigSwitcher

    # Test Anthropic provider
    config_data = {
        "apiProvider": "anthropic",
        "anthropicApiKey": "sk-test-key"
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(config_data, f)
        config_path = f.name

    try:
        switcher = ConfigSwitcher(config_path)
        assert switcher.get_current_provider() == "anthropic"
    finally:
        os.unlink(config_path)

    # Test Bedrock provider
    config_data = {
        "apiProvider": "bedrock",
        "awsAccessKeyId": "AKIATEST123"
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(config_data, f)
        config_path = f.name

    try:
        switcher = ConfigSwitcher(config_path)
        assert switcher.get_current_provider() == "bedrock"
    finally:
        os.unlink(config_path)


def test_preserve_other_settings():
    """Test that switching preserves unrelated settings."""
    from claude_monitor.switcher import ConfigSwitcher

    config_data = {
        "apiProvider": "anthropic",
        "anthropicApiKey": "sk-test-key",
        "theme": "dark",
        "fontSize": 14,
        "customSettings": {
            "nested": "value"
        }
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(config_data, f)
        config_path = f.name

    try:
        switcher = ConfigSwitcher(config_path)

        bedrock_config = {
            "aws_access_key_id": "AKIATEST123",
            "aws_secret_access_key": "secret123",
            "aws_region": "us-east-1",
            "model": "test-model"
        }

        switcher.switch_to_bedrock(bedrock_config)

        new_config = switcher.read_config()

        # Provider should change
        assert new_config["apiProvider"] == "bedrock"

        # Other settings should be preserved
        assert new_config["theme"] == "dark"
        assert new_config["fontSize"] == 14
        assert new_config["customSettings"]["nested"] == "value"
        assert new_config["anthropicApiKey"] == "sk-test-key"
    finally:
        os.unlink(config_path)


def test_missing_config_file():
    """Test handling of missing configuration file."""
    from claude_monitor.switcher import ConfigSwitcher, SwitcherError

    with pytest.raises(SwitcherError):
        switcher = ConfigSwitcher("/nonexistent/path/config.json")
        switcher.read_config()


def test_invalid_json_config():
    """Test handling of invalid JSON in config file."""
    from claude_monitor.switcher import ConfigSwitcher, SwitcherError

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        f.write("{ invalid json }")
        config_path = f.name

    try:
        switcher = ConfigSwitcher(config_path)

        with pytest.raises(SwitcherError):
            switcher.read_config()
    finally:
        os.unlink(config_path)


def test_list_backups():
    """Test listing available backup files."""
    from claude_monitor.switcher import ConfigSwitcher

    config_data = {
        "apiProvider": "anthropic",
        "anthropicApiKey": "sk-test-key"
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(config_data, f)
        config_path = f.name

    try:
        switcher = ConfigSwitcher(config_path)

        # Create multiple backups
        backup1 = switcher.backup_config()
        import time
        time.sleep(0.1)  # Ensure different timestamps
        backup2 = switcher.backup_config()

        # List backups
        backups = switcher.list_backups()

        assert len(backups) >= 2
        assert backup1 in backups
        assert backup2 in backups

        # Clean up
        for backup in backups:
            if os.path.exists(backup):
                os.unlink(backup)
    finally:
        os.unlink(config_path)
