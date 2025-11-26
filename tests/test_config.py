"""Tests for configuration management."""

import os
import tempfile
import pytest
from pathlib import Path


def test_load_valid_config():
    """Test loading a valid YAML configuration file."""
    from claude_monitor.config import Config

    config_content = """
primary_service: anthropic
check_interval: 60
thresholds:
  switch_threshold: 90
  restore_threshold: 50
anthropic:
  api_key: "test-key-123"
  api_base: "https://api.anthropic.com"
bedrock:
  aws_access_key_id: "test-access"
  aws_secret_access_key: "test-secret"
  aws_region: "us-east-1"
  model: "anthropic.claude-3-5-sonnet-20241022-v2:0"
claude_code_config: "~/.claude/settings.json"
logging:
  log_file: "/var/log/claude-monitor.log"
  log_level: "INFO"
notifications:
  desktop: true
  email:
    enabled: false
behavior:
  auto_restore: true
  verify_switch: true
  max_retries: 3
  retry_backoff: 2
"""

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(config_content)
        config_path = f.name

    try:
        config = Config.load(config_path)

        assert config.primary_service == "anthropic"
        assert config.check_interval == 60
        assert config.thresholds["switch_threshold"] == 90
        assert config.anthropic["api_key"] == "test-key-123"
        assert config.bedrock["aws_region"] == "us-east-1"
        assert config.behavior["auto_restore"] is True
    finally:
        os.unlink(config_path)


def test_config_path_expansion():
    """Test that ~ is expanded in paths."""
    from claude_monitor.config import Config

    config_content = """
primary_service: anthropic
check_interval: 60
thresholds:
  switch_threshold: 90
  restore_threshold: 50
anthropic:
  api_key: "test-key"
  api_base: "https://api.anthropic.com"
bedrock:
  aws_access_key_id: "test"
  aws_secret_access_key: "test"
  aws_region: "us-east-1"
  model: "test-model"
claude_code_config: "~/test/settings.json"
logging:
  log_file: "~/logs/test.log"
  log_level: "INFO"
notifications:
  desktop: true
behavior:
  auto_restore: true
  verify_switch: true
  max_retries: 3
  retry_backoff: 2
"""

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(config_content)
        config_path = f.name

    try:
        config = Config.load(config_path)

        # Check that ~ is expanded
        assert not config.claude_code_config.startswith('~')
        assert config.claude_code_config.startswith(str(Path.home()))
        assert not config.logging["log_file"].startswith('~')
    finally:
        os.unlink(config_path)


def test_missing_required_field():
    """Test that missing required fields raise validation error."""
    from claude_monitor.config import Config, ConfigValidationError

    config_content = """
primary_service: anthropic
check_interval: 60
# Missing thresholds section
anthropic:
  api_key: "test-key"
  api_base: "https://api.anthropic.com"
"""

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(config_content)
        config_path = f.name

    try:
        with pytest.raises(ConfigValidationError):
            Config.load(config_path)
    finally:
        os.unlink(config_path)


def test_invalid_yaml():
    """Test handling of invalid YAML syntax."""
    from claude_monitor.config import Config, ConfigLoadError

    config_content = """
primary_service: anthropic
  invalid indentation:
check_interval: 60
"""

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(config_content)
        config_path = f.name

    try:
        with pytest.raises(ConfigLoadError):
            Config.load(config_path)
    finally:
        os.unlink(config_path)


def test_missing_config_file():
    """Test handling of non-existent config file."""
    from claude_monitor.config import Config, ConfigLoadError

    with pytest.raises(ConfigLoadError):
        Config.load("/nonexistent/path/config.yaml")


def test_invalid_threshold_values():
    """Test validation of threshold values (must be 0-100)."""
    from claude_monitor.config import Config, ConfigValidationError

    config_content = """
primary_service: anthropic
check_interval: 60
thresholds:
  switch_threshold: 150  # Invalid: > 100
  restore_threshold: 50
anthropic:
  api_key: "test-key"
  api_base: "https://api.anthropic.com"
bedrock:
  aws_access_key_id: "test"
  aws_secret_access_key: "test"
  aws_region: "us-east-1"
  model: "test-model"
claude_code_config: "~/.claude/settings.json"
logging:
  log_file: "/var/log/test.log"
  log_level: "INFO"
notifications:
  desktop: true
behavior:
  auto_restore: true
  verify_switch: true
  max_retries: 3
  retry_backoff: 2
"""

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(config_content)
        config_path = f.name

    try:
        with pytest.raises(ConfigValidationError):
            Config.load(config_path)
    finally:
        os.unlink(config_path)


def test_invalid_primary_service():
    """Test validation of primary_service value."""
    from claude_monitor.config import Config, ConfigValidationError

    config_content = """
primary_service: invalid_service  # Must be 'anthropic' or 'bedrock'
check_interval: 60
thresholds:
  switch_threshold: 90
  restore_threshold: 50
anthropic:
  api_key: "test-key"
  api_base: "https://api.anthropic.com"
bedrock:
  aws_access_key_id: "test"
  aws_secret_access_key: "test"
  aws_region: "us-east-1"
  model: "test-model"
claude_code_config: "~/.claude/settings.json"
logging:
  log_file: "/var/log/test.log"
  log_level: "INFO"
notifications:
  desktop: true
behavior:
  auto_restore: true
  verify_switch: true
  max_retries: 3
  retry_backoff: 2
"""

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(config_content)
        config_path = f.name

    try:
        with pytest.raises(ConfigValidationError):
            Config.load(config_path)
    finally:
        os.unlink(config_path)


def test_get_anthropic_credentials():
    """Test retrieving Anthropic credentials."""
    from claude_monitor.config import Config

    config_content = """
primary_service: anthropic
check_interval: 60
thresholds:
  switch_threshold: 90
  restore_threshold: 50
anthropic:
  api_key: "sk-test-key-123"
  api_base: "https://api.anthropic.com"
bedrock:
  aws_access_key_id: "test"
  aws_secret_access_key: "test"
  aws_region: "us-east-1"
  model: "test-model"
claude_code_config: "~/.claude/settings.json"
logging:
  log_file: "/var/log/test.log"
  log_level: "INFO"
notifications:
  desktop: true
behavior:
  auto_restore: true
  verify_switch: true
  max_retries: 3
  retry_backoff: 2
"""

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(config_content)
        config_path = f.name

    try:
        config = Config.load(config_path)
        creds = config.get_anthropic_credentials()

        assert creds["api_key"] == "sk-test-key-123"
        assert creds["api_base"] == "https://api.anthropic.com"
    finally:
        os.unlink(config_path)


def test_get_bedrock_credentials():
    """Test retrieving AWS Bedrock credentials."""
    from claude_monitor.config import Config

    config_content = """
primary_service: anthropic
check_interval: 60
thresholds:
  switch_threshold: 90
  restore_threshold: 50
anthropic:
  api_key: "test"
  api_base: "https://api.anthropic.com"
bedrock:
  aws_access_key_id: "AKIATEST123"
  aws_secret_access_key: "secret123"
  aws_region: "us-west-2"
  model: "anthropic.claude-3-5-sonnet-20241022-v2:0"
claude_code_config: "~/.claude/settings.json"
logging:
  log_file: "/var/log/test.log"
  log_level: "INFO"
notifications:
  desktop: true
behavior:
  auto_restore: true
  verify_switch: true
  max_retries: 3
  retry_backoff: 2
"""

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(config_content)
        config_path = f.name

    try:
        config = Config.load(config_path)
        creds = config.get_bedrock_credentials()

        assert creds["aws_access_key_id"] == "AKIATEST123"
        assert creds["aws_secret_access_key"] == "secret123"
        assert creds["aws_region"] == "us-west-2"
        assert creds["model"] == "anthropic.claude-3-5-sonnet-20241022-v2:0"
    finally:
        os.unlink(config_path)
