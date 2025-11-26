"""Main daemon for monitoring Claude API usage."""

import os
import sys
import time
import signal
import logging
from typing import Dict, Any, Optional
from pathlib import Path

from claude_monitor.config import Config
from claude_monitor.monitor import UsageMonitor, MonitorError
from claude_monitor.switcher import ConfigSwitcher, SwitcherError


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ClaudeMonitorDaemon:
    """Main daemon for monitoring and switching Claude Code providers."""

    def __init__(self, config_path: str):
        """
        Initialize daemon with configuration.

        Args:
            config_path: Path to configuration file
        """
        self.config_path = config_path
        self.config = Config.load(config_path)
        self.is_running = False
        self._shutdown_requested = False

        # Configure logging from config
        log_level = getattr(logging, self.config.logging["log_level"].upper())
        logger.setLevel(log_level)

        # Add file handler if log file is specified
        log_file = self.config.logging["log_file"]
        if log_file:
            # Ensure log directory exists
            log_dir = Path(log_file).parent
            log_dir.mkdir(parents=True, exist_ok=True)

            file_handler = logging.FileHandler(log_file)
            file_handler.setLevel(log_level)
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)

        # Initialize monitor
        anthropic_creds = self.config.get_anthropic_credentials()
        self.monitor = UsageMonitor(
            api_key=anthropic_creds["api_key"],
            api_base=anthropic_creds["api_base"],
            max_retries=self.config.behavior["max_retries"],
            retry_backoff=self.config.behavior["retry_backoff"]
        )

        # Initialize switcher
        self.switcher = ConfigSwitcher(self.config.claude_code_config)

        # Track last usage for reset detection
        self._last_usage: Optional[Dict[str, Any]] = None

        logger.info(f"Daemon initialized with config: {config_path}")

    def setup_signal_handlers(self) -> None:
        """Setup signal handlers for graceful shutdown."""
        def signal_handler(signum, frame):
            logger.info(f"Received signal {signum}, initiating shutdown...")
            self.shutdown()

        signal.signal(signal.SIGTERM, signal_handler)
        signal.signal(signal.SIGINT, signal_handler)

    def shutdown(self) -> None:
        """Request daemon shutdown."""
        logger.info("Shutdown requested")
        self.is_running = False
        self._shutdown_requested = True

    def get_current_provider(self) -> str:
        """
        Get current API provider from Claude Code config.

        Returns:
            Provider name ("anthropic" or "bedrock")
        """
        try:
            return self.switcher.get_current_provider()
        except Exception as e:
            logger.error(f"Failed to get current provider: {e}")
            return "unknown"

    def _perform_switch_to_bedrock(self) -> bool:
        """
        Perform switch to AWS Bedrock.

        Returns:
            True if switch was successful or already on Bedrock
        """
        try:
            current = self.get_current_provider()

            # Don't switch if already on bedrock
            if current == "bedrock":
                logger.info("Already using Bedrock, skipping switch")
                return True

            logger.warning("Token threshold exceeded, switching to AWS Bedrock...")

            bedrock_creds = self.config.get_bedrock_credentials()
            backup_path = self.switcher.perform_switch(
                "bedrock",
                bedrock_creds,
                create_backup=True
            )

            logger.info(f"Switched to Bedrock (backup: {backup_path})")
            return True

        except Exception as e:
            logger.error(f"Failed to switch to Bedrock: {e}")
            return False

    def _perform_switch_to_anthropic(self) -> bool:
        """
        Perform switch to Anthropic API.

        Returns:
            True if switch was successful or already on Anthropic
        """
        try:
            current = self.get_current_provider()

            # Don't switch if already on anthropic
            if current == "anthropic":
                logger.info("Already using Anthropic, skipping switch")
                return True

            logger.info("Usage reset detected, restoring to Anthropic API...")

            anthropic_creds = self.config.get_anthropic_credentials()
            backup_path = self.switcher.perform_switch(
                "anthropic",
                anthropic_creds,
                create_backup=True
            )

            logger.info(f"Switched to Anthropic (backup: {backup_path})")
            return True

        except Exception as e:
            logger.error(f"Failed to switch to Anthropic: {e}")
            return False

    def _check_and_switch(self, usage_data: Dict[str, Any]) -> None:
        """
        Check if threshold is exceeded and switch to Bedrock if needed.

        Args:
            usage_data: Current usage data
        """
        threshold = self.config.thresholds["switch_threshold"]

        if self.monitor.is_threshold_exceeded(usage_data, threshold):
            percentage = self.monitor.calculate_usage_percentage(usage_data)
            logger.warning(
                f"Usage at {percentage}% (threshold: {threshold}%), "
                f"switching to backup service"
            )
            self._perform_switch_to_bedrock()

    def _check_and_restore(self, usage_data: Dict[str, Any]) -> None:
        """
        Check if usage has reset and restore to primary if configured.

        Args:
            usage_data: Current usage data
        """
        # Only restore if auto_restore is enabled
        if not self.config.behavior.get("auto_restore", True):
            return

        # Only check if we're not on primary service
        current = self.get_current_provider()
        primary = self.config.primary_service

        if current == primary:
            return

        # Check if usage is below restore threshold
        restore_threshold = self.config.thresholds["restore_threshold"]
        percentage = self.monitor.calculate_usage_percentage(usage_data)

        if percentage < restore_threshold:
            logger.info(
                f"Usage at {percentage}% (below restore threshold: {restore_threshold}%), "
                f"restoring to primary service"
            )

            if primary == "anthropic":
                self._perform_switch_to_anthropic()
            else:
                self._perform_switch_to_bedrock()

        # Also check for usage reset (billing period rollover)
        elif self._last_usage and self.monitor.has_usage_reset(self._last_usage, usage_data):
            logger.info("Usage reset detected, restoring to primary service")

            if primary == "anthropic":
                self._perform_switch_to_anthropic()
            else:
                self._perform_switch_to_bedrock()

    def check_usage_and_act(self) -> None:
        """Check current usage and take action if needed."""
        try:
            # Fetch current usage
            usage_data = self.monitor.fetch_usage()

            percentage = self.monitor.calculate_usage_percentage(usage_data)
            logger.debug(f"Current usage: {percentage}%")

            # Check if we need to switch to backup
            self._check_and_switch(usage_data)

            # Check if we need to restore to primary
            self._check_and_restore(usage_data)

            # Store for next iteration
            self._last_usage = usage_data

        except MonitorError as e:
            logger.error(f"Failed to check usage: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during usage check: {e}")

    def run(self) -> None:
        """Main daemon loop."""
        logger.info("Starting Claude Monitor daemon...")

        self.is_running = True
        self.setup_signal_handlers()

        check_interval = self.config.check_interval

        logger.info(f"Monitoring every {check_interval} seconds")
        logger.info(f"Primary service: {self.config.primary_service}")
        logger.info(f"Current provider: {self.get_current_provider()}")

        while self.is_running and not self._shutdown_requested:
            try:
                self.check_usage_and_act()

                # Sleep in small increments to allow responsive shutdown
                for _ in range(check_interval * 10):
                    if not self.is_running or self._shutdown_requested:
                        break
                    time.sleep(0.1)

            except KeyboardInterrupt:
                logger.info("Keyboard interrupt received")
                break
            except Exception as e:
                logger.error(f"Error in main loop: {e}")
                # Sleep briefly before retrying
                time.sleep(5)

        logger.info("Daemon stopped")

    def get_status(self) -> Dict[str, Any]:
        """
        Get current daemon status.

        Returns:
            Dictionary with status information
        """
        status = {
            "is_running": self.is_running,
            "current_provider": self.get_current_provider(),
            "primary_service": self.config.primary_service,
            "check_interval": self.config.check_interval,
            "thresholds": self.config.thresholds,
        }

        # Add usage info if available
        if self._last_usage:
            status["last_usage"] = self.monitor.get_usage_summary(self._last_usage)
            status["last_check_percentage"] = self.monitor.calculate_usage_percentage(
                self._last_usage
            )

        return status
