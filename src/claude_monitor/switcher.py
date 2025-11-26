"""Configuration file switcher for Claude Code."""

import os
import json
import shutil
import tempfile
import logging
from pathlib import Path
from typing import Dict, Any, List
from datetime import datetime


logger = logging.getLogger(__name__)


class SwitcherError(Exception):
    """Raised when configuration switching operations fail."""
    pass


class ConfigSwitcher:
    """Manage Claude Code configuration switching between providers."""

    def __init__(self, config_path: str):
        """
        Initialize configuration switcher.

        Args:
            config_path: Path to Claude Code settings.json
        """
        self.config_path = Path(config_path).expanduser()
        self.backup_dir = self.config_path.parent / "backups"

    def read_config(self) -> Dict[str, Any]:
        """
        Read current Claude Code configuration.

        Returns:
            Configuration dictionary

        Raises:
            SwitcherError: If reading fails
        """
        try:
            with open(self.config_path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            raise SwitcherError(f"Configuration file not found: {self.config_path}")
        except json.JSONDecodeError as e:
            raise SwitcherError(f"Invalid JSON in configuration file: {e}")
        except Exception as e:
            raise SwitcherError(f"Failed to read configuration: {e}")

    def write_config(self, config: Dict[str, Any]) -> None:
        """
        Write configuration atomically using temp file + rename.

        Args:
            config: Configuration dictionary to write

        Raises:
            SwitcherError: If writing fails
        """
        try:
            # Write to temporary file first
            temp_fd, temp_path = tempfile.mkstemp(
                dir=self.config_path.parent,
                suffix='.json',
                prefix='.settings.tmp.'
            )

            try:
                with os.fdopen(temp_fd, 'w') as f:
                    json.dump(config, f, indent=2)
                    f.flush()
                    os.fsync(f.fileno())

                # Atomic rename
                os.replace(temp_path, self.config_path)

            except Exception:
                # Clean up temp file on error
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
                raise

        except Exception as e:
            raise SwitcherError(f"Failed to write configuration: {e}")

    def backup_config(self) -> str:
        """
        Create a backup of the current configuration.

        Returns:
            Path to backup file

        Raises:
            SwitcherError: If backup fails
        """
        try:
            # Ensure backup directory exists
            self.backup_dir.mkdir(parents=True, exist_ok=True)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            backup_path = self.backup_dir / f"settings.json.backup.{timestamp}"

            shutil.copy2(self.config_path, backup_path)

            logger.info(f"Created backup: {backup_path}")
            return str(backup_path)

        except Exception as e:
            raise SwitcherError(f"Failed to create backup: {e}")

    def rollback(self, backup_path: str) -> None:
        """
        Restore configuration from a backup.

        Args:
            backup_path: Path to backup file

        Raises:
            SwitcherError: If rollback fails
        """
        try:
            if not os.path.exists(backup_path):
                raise SwitcherError(f"Backup file not found: {backup_path}")

            # Verify backup is valid JSON
            with open(backup_path, 'r') as f:
                backup_config = json.load(f)

            # Restore atomically
            self.write_config(backup_config)

            logger.info(f"Rolled back to backup: {backup_path}")

        except json.JSONDecodeError as e:
            raise SwitcherError(f"Invalid backup file: {e}")
        except Exception as e:
            raise SwitcherError(f"Failed to rollback: {e}")

    def switch_to_bedrock(self, bedrock_config: Dict[str, str]) -> None:
        """
        Switch Claude Code to use AWS Bedrock.

        Args:
            bedrock_config: Dictionary with AWS credentials and model

        Raises:
            SwitcherError: If switch fails
        """
        try:
            # Read current config
            config = self.read_config()

            # Update to Bedrock
            config["apiProvider"] = "bedrock"
            config["awsAccessKeyId"] = bedrock_config["aws_access_key_id"]
            config["awsSecretAccessKey"] = bedrock_config["aws_secret_access_key"]
            config["awsRegion"] = bedrock_config["aws_region"]
            config["bedrockModel"] = bedrock_config["model"]

            # Write updated config
            self.write_config(config)

            logger.info("Switched to AWS Bedrock")

        except Exception as e:
            raise SwitcherError(f"Failed to switch to Bedrock: {e}")

    def switch_to_anthropic(self, anthropic_config: Dict[str, str]) -> None:
        """
        Switch Claude Code to use Anthropic API.

        Args:
            anthropic_config: Dictionary with Anthropic credentials

        Raises:
            SwitcherError: If switch fails
        """
        try:
            # Read current config
            config = self.read_config()

            # Update to Anthropic
            config["apiProvider"] = "anthropic"
            config["anthropicApiKey"] = anthropic_config["api_key"]

            # Write updated config
            self.write_config(config)

            logger.info("Switched to Anthropic API")

        except Exception as e:
            raise SwitcherError(f"Failed to switch to Anthropic: {e}")

    def get_current_provider(self) -> str:
        """
        Get the currently configured API provider.

        Returns:
            Provider name ("anthropic" or "bedrock")

        Raises:
            SwitcherError: If provider cannot be determined
        """
        try:
            config = self.read_config()
            return config.get("apiProvider", "unknown")
        except Exception as e:
            raise SwitcherError(f"Failed to get current provider: {e}")

    def list_backups(self) -> List[str]:
        """
        List available backup files, sorted by timestamp (newest first).

        Returns:
            List of backup file paths
        """
        try:
            backups = list(self.backup_dir.glob("settings.json.backup.*"))
            # Sort by modification time, newest first
            backups.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            return [str(p) for p in backups]
        except Exception as e:
            logger.warning(f"Failed to list backups: {e}")
            return []

    def perform_switch(
        self,
        target_provider: str,
        credentials: Dict[str, str],
        create_backup: bool = True
    ) -> str:
        """
        Perform a complete provider switch with optional backup.

        Args:
            target_provider: Target provider ("anthropic" or "bedrock")
            credentials: Provider credentials
            create_backup: Whether to create a backup before switching

        Returns:
            Path to backup file if created, empty string otherwise

        Raises:
            SwitcherError: If switch fails
        """
        backup_path = ""

        try:
            # Create backup if requested
            if create_backup:
                backup_path = self.backup_config()

            # Perform switch
            if target_provider == "bedrock":
                self.switch_to_bedrock(credentials)
            elif target_provider == "anthropic":
                self.switch_to_anthropic(credentials)
            else:
                raise SwitcherError(f"Unknown provider: {target_provider}")

            logger.info(f"Successfully switched to {target_provider}")
            return backup_path

        except Exception as e:
            # If we created a backup and switch failed, try to rollback
            if backup_path and os.path.exists(backup_path):
                try:
                    logger.warning(f"Switch failed, attempting rollback: {e}")
                    self.rollback(backup_path)
                    logger.info("Rollback successful")
                except Exception as rollback_error:
                    logger.error(f"Rollback also failed: {rollback_error}")

            raise SwitcherError(f"Failed to perform switch: {e}")
