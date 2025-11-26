"""Configuration management for Claude Monitor."""

import os
from pathlib import Path
from typing import Dict, Any
import yaml


class ConfigLoadError(Exception):
    """Raised when configuration file cannot be loaded."""
    pass


class ConfigValidationError(Exception):
    """Raised when configuration validation fails."""
    pass


class Config:
    """Configuration manager for Claude Monitor."""

    REQUIRED_FIELDS = [
        "primary_service",
        "check_interval",
        "thresholds",
        "anthropic",
        "bedrock",
        "claude_code_config",
        "logging",
        "notifications",
        "behavior",
    ]

    REQUIRED_THRESHOLD_FIELDS = ["switch_threshold", "restore_threshold"]
    REQUIRED_ANTHROPIC_FIELDS = ["api_key", "api_base"]
    REQUIRED_BEDROCK_FIELDS = ["aws_access_key_id", "aws_secret_access_key", "aws_region", "model"]
    REQUIRED_LOGGING_FIELDS = ["log_file", "log_level"]
    REQUIRED_BEHAVIOR_FIELDS = ["auto_restore", "verify_switch", "max_retries", "retry_backoff"]

    VALID_SERVICES = ["anthropic", "bedrock"]

    def __init__(self, data: Dict[str, Any]):
        """
        Initialize configuration with validated data.

        Args:
            data: Configuration dictionary

        Raises:
            ConfigValidationError: If validation fails
        """
        self._data = data
        self._validate()
        self._expand_paths()

    @classmethod
    def load(cls, config_path: str) -> "Config":
        """
        Load configuration from YAML file.

        Args:
            config_path: Path to configuration file

        Returns:
            Config instance

        Raises:
            ConfigLoadError: If file cannot be loaded
            ConfigValidationError: If validation fails
        """
        try:
            with open(config_path, 'r') as f:
                data = yaml.safe_load(f)
        except FileNotFoundError:
            raise ConfigLoadError(f"Configuration file not found: {config_path}")
        except yaml.YAMLError as e:
            raise ConfigLoadError(f"Invalid YAML syntax: {e}")
        except Exception as e:
            raise ConfigLoadError(f"Failed to load configuration: {e}")

        if data is None:
            raise ConfigLoadError("Configuration file is empty")

        return cls(data)

    def _validate(self):
        """
        Validate configuration data.

        Raises:
            ConfigValidationError: If validation fails
        """
        # Check required top-level fields
        for field in self.REQUIRED_FIELDS:
            if field not in self._data:
                raise ConfigValidationError(f"Missing required field: {field}")

        # Validate primary_service
        if self._data["primary_service"] not in self.VALID_SERVICES:
            raise ConfigValidationError(
                f"Invalid primary_service: {self._data['primary_service']}. "
                f"Must be one of: {', '.join(self.VALID_SERVICES)}"
            )

        # Validate thresholds
        for field in self.REQUIRED_THRESHOLD_FIELDS:
            if field not in self._data["thresholds"]:
                raise ConfigValidationError(f"Missing required threshold field: {field}")

            value = self._data["thresholds"][field]
            if not isinstance(value, (int, float)) or value < 0 or value > 100:
                raise ConfigValidationError(
                    f"Invalid threshold value for {field}: {value}. Must be between 0 and 100."
                )

        # Validate Anthropic fields
        for field in self.REQUIRED_ANTHROPIC_FIELDS:
            if field not in self._data["anthropic"]:
                raise ConfigValidationError(f"Missing required Anthropic field: {field}")

        # Validate Bedrock fields
        for field in self.REQUIRED_BEDROCK_FIELDS:
            if field not in self._data["bedrock"]:
                raise ConfigValidationError(f"Missing required Bedrock field: {field}")

        # Validate logging fields
        for field in self.REQUIRED_LOGGING_FIELDS:
            if field not in self._data["logging"]:
                raise ConfigValidationError(f"Missing required logging field: {field}")

        # Validate behavior fields
        for field in self.REQUIRED_BEHAVIOR_FIELDS:
            if field not in self._data["behavior"]:
                raise ConfigValidationError(f"Missing required behavior field: {field}")

    def _expand_paths(self):
        """Expand ~ and environment variables in paths."""
        # Expand claude_code_config path
        self._data["claude_code_config"] = os.path.expanduser(self._data["claude_code_config"])

        # Expand log file path
        self._data["logging"]["log_file"] = os.path.expanduser(self._data["logging"]["log_file"])

    @property
    def primary_service(self) -> str:
        """Get primary service name."""
        return self._data["primary_service"]

    @property
    def check_interval(self) -> int:
        """Get check interval in seconds."""
        return self._data["check_interval"]

    @property
    def thresholds(self) -> Dict[str, float]:
        """Get threshold configuration."""
        return self._data["thresholds"]

    @property
    def anthropic(self) -> Dict[str, str]:
        """Get Anthropic configuration."""
        return self._data["anthropic"]

    @property
    def bedrock(self) -> Dict[str, str]:
        """Get Bedrock configuration."""
        return self._data["bedrock"]

    @property
    def claude_code_config(self) -> str:
        """Get Claude Code configuration file path."""
        return self._data["claude_code_config"]

    @property
    def logging(self) -> Dict[str, str]:
        """Get logging configuration."""
        return self._data["logging"]

    @property
    def notifications(self) -> Dict[str, Any]:
        """Get notifications configuration."""
        return self._data["notifications"]

    @property
    def behavior(self) -> Dict[str, Any]:
        """Get behavior configuration."""
        return self._data["behavior"]

    def get_anthropic_credentials(self) -> Dict[str, str]:
        """
        Get Anthropic API credentials.

        Returns:
            Dictionary with api_key and api_base
        """
        return {
            "api_key": self._data["anthropic"]["api_key"],
            "api_base": self._data["anthropic"]["api_base"],
        }

    def get_bedrock_credentials(self) -> Dict[str, str]:
        """
        Get AWS Bedrock credentials.

        Returns:
            Dictionary with AWS credentials and model
        """
        return {
            "aws_access_key_id": self._data["bedrock"]["aws_access_key_id"],
            "aws_secret_access_key": self._data["bedrock"]["aws_secret_access_key"],
            "aws_region": self._data["bedrock"]["aws_region"],
            "model": self._data["bedrock"]["model"],
        }
