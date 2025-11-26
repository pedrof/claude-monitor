"""Notification system for Claude Monitor."""

import logging
import subprocess
from typing import Optional


logger = logging.getLogger(__name__)


class Notifier:
    """Handle desktop and email notifications."""

    def __init__(self, config: dict):
        """
        Initialize notifier with configuration.

        Args:
            config: Notifications configuration dictionary
        """
        self.config = config
        self.desktop_enabled = config.get("desktop", False)
        self.email_config = config.get("email", {})
        self.email_enabled = self.email_config.get("enabled", False)

    def send_desktop_notification(self, title: str, message: str, urgency: str = "normal") -> bool:
        """
        Send a desktop notification using notify-send.

        Args:
            title: Notification title
            message: Notification message
            urgency: Urgency level ("low", "normal", "critical")

        Returns:
            True if notification was sent successfully
        """
        if not self.desktop_enabled:
            return False

        try:
            # Try notify-send (Linux)
            subprocess.run(
                ["notify-send", "-u", urgency, title, message],
                check=True,
                capture_output=True,
                timeout=5
            )
            logger.debug(f"Desktop notification sent: {title}")
            return True

        except FileNotFoundError:
            logger.warning("notify-send not found, desktop notifications disabled")
            self.desktop_enabled = False
            return False

        except subprocess.TimeoutExpired:
            logger.warning("Desktop notification timed out")
            return False

        except Exception as e:
            logger.warning(f"Failed to send desktop notification: {e}")
            return False

    def send_email_notification(self, subject: str, body: str) -> bool:
        """
        Send an email notification.

        Args:
            subject: Email subject
            body: Email body

        Returns:
            True if email was sent successfully
        """
        if not self.email_enabled:
            return False

        try:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart

            smtp_host = self.email_config["smtp_host"]
            smtp_port = self.email_config["smtp_port"]
            smtp_user = self.email_config["smtp_user"]
            smtp_password = self.email_config["smtp_password"]
            from_addr = self.email_config["from_addr"]
            to_addr = self.email_config["to_addr"]

            # Create message
            msg = MIMEMultipart()
            msg["From"] = from_addr
            msg["To"] = to_addr
            msg["Subject"] = subject

            msg.attach(MIMEText(body, "plain"))

            # Send email
            with smtplib.SMTP(smtp_host, smtp_port) as server:
                server.starttls()
                server.login(smtp_user, smtp_password)
                server.send_message(msg)

            logger.info(f"Email notification sent: {subject}")
            return True

        except KeyError as e:
            logger.error(f"Missing email configuration: {e}")
            self.email_enabled = False
            return False

        except Exception as e:
            logger.error(f"Failed to send email notification: {e}")
            return False

    def notify_switch(self, from_provider: str, to_provider: str, reason: str) -> None:
        """
        Notify about a provider switch.

        Args:
            from_provider: Original provider
            to_provider: New provider
            reason: Reason for switch
        """
        title = "Claude Monitor: Provider Switch"
        message = f"Switched from {from_provider} to {to_provider}. Reason: {reason}"

        self.send_desktop_notification(title, message, urgency="normal")

        if self.email_enabled:
            body = f"""Claude Monitor has switched API providers.

From: {from_provider}
To: {to_provider}
Reason: {reason}
Time: {self._get_timestamp()}

This is an automated notification from Claude Monitor daemon.
"""
            self.send_email_notification(title, body)

    def notify_threshold_warning(self, percentage: float, threshold: float) -> None:
        """
        Notify about approaching token threshold.

        Args:
            percentage: Current usage percentage
            threshold: Threshold percentage
        """
        title = "Claude Monitor: Threshold Warning"
        message = f"Token usage at {percentage:.1f}% (threshold: {threshold}%)"

        self.send_desktop_notification(title, message, urgency="normal")

    def notify_error(self, error_message: str) -> None:
        """
        Notify about an error condition.

        Args:
            error_message: Error message
        """
        title = "Claude Monitor: Error"
        message = f"Error: {error_message}"

        self.send_desktop_notification(title, message, urgency="critical")

        if self.email_enabled:
            body = f"""Claude Monitor encountered an error.

Error: {error_message}
Time: {self._get_timestamp()}

Please check the daemon logs for more information.
"""
            self.send_email_notification(title, body)

    def _get_timestamp(self) -> str:
        """Get current timestamp as string."""
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
