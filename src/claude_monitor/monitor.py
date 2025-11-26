"""API usage monitoring for Anthropic API."""

import time
import logging
from typing import Dict, Any, Optional
import requests


logger = logging.getLogger(__name__)


class MonitorError(Exception):
    """Raised when monitoring operations fail."""
    pass


class UsageMonitor:
    """Monitor Anthropic API usage and detect threshold violations."""

    def __init__(
        self,
        api_key: str,
        api_base: str = "https://api.anthropic.com",
        max_retries: int = 3,
        retry_backoff: float = 2.0,
        timeout: float = 10.0
    ):
        """
        Initialize usage monitor.

        Args:
            api_key: Anthropic API key
            api_base: API base URL
            max_retries: Maximum number of retry attempts
            retry_backoff: Backoff multiplier for retries (seconds)
            timeout: Request timeout in seconds
        """
        self.api_key = api_key
        self.api_base = api_base.rstrip('/')
        self.max_retries = max_retries
        self.retry_backoff = retry_backoff
        self.timeout = timeout
        self._last_usage: Optional[Dict[str, Any]] = None

    def fetch_usage(self) -> Dict[str, Any]:
        """
        Fetch current usage data from Anthropic API.

        Returns:
            Dictionary containing usage and limits data

        Raises:
            MonitorError: If fetching fails after all retries
        """
        url = f"{self.api_base}/v1/usage"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01"
        }

        last_exception = None
        for attempt in range(self.max_retries):
            try:
                response = requests.get(
                    url,
                    headers=headers,
                    timeout=self.timeout
                )

                if response.status_code == 200:
                    try:
                        data = response.json()
                        self._last_usage = data
                        return data
                    except ValueError as e:
                        raise MonitorError(f"Invalid JSON response: {e}")
                else:
                    raise MonitorError(
                        f"API returned status {response.status_code}: {response.text}"
                    )

            except requests.exceptions.Timeout as e:
                last_exception = MonitorError(f"Request timeout: {e}")
                logger.warning(f"Attempt {attempt + 1}/{self.max_retries} timed out")
            except requests.exceptions.ConnectionError as e:
                last_exception = MonitorError(f"Connection error: {e}")
                logger.warning(f"Attempt {attempt + 1}/{self.max_retries} connection failed")
            except requests.exceptions.RequestException as e:
                last_exception = MonitorError(f"Request failed: {e}")
                logger.warning(f"Attempt {attempt + 1}/{self.max_retries} failed: {e}")
            except MonitorError as e:
                last_exception = e
                logger.warning(f"Attempt {attempt + 1}/{self.max_retries} failed: {e}")

            # Wait before retrying (exponential backoff)
            if attempt < self.max_retries - 1:
                wait_time = self.retry_backoff * (2 ** attempt)
                time.sleep(wait_time)

        # All retries failed
        raise last_exception or MonitorError("Failed to fetch usage data")

    def calculate_usage_percentage(self, usage_data: Dict[str, Any]) -> float:
        """
        Calculate usage percentage based on total tokens.

        Args:
            usage_data: Usage data dictionary with 'usage' and 'limits' keys

        Returns:
            Usage percentage (0-100)
        """
        used = usage_data["usage"]["total_tokens"]
        limit = usage_data["limits"]["total_tokens"]

        if limit == 0:
            return 0.0

        percentage = (used / limit) * 100
        return round(percentage, 2)

    def is_threshold_exceeded(
        self,
        usage_data: Dict[str, Any],
        threshold: float
    ) -> bool:
        """
        Check if usage threshold is exceeded.

        Args:
            usage_data: Usage data dictionary
            threshold: Threshold percentage (0-100)

        Returns:
            True if threshold is met or exceeded
        """
        percentage = self.calculate_usage_percentage(usage_data)
        return percentage >= threshold

    def has_usage_reset(
        self,
        old_usage: Dict[str, Any],
        new_usage: Dict[str, Any]
    ) -> bool:
        """
        Detect if usage has been reset (new billing period).

        A reset is detected if current usage is significantly lower than
        previous usage (e.g., dropped by more than 50%).

        Args:
            old_usage: Previous usage data
            new_usage: Current usage data

        Returns:
            True if usage appears to have reset
        """
        old_tokens = old_usage["usage"]["total_tokens"]
        new_tokens = new_usage["usage"]["total_tokens"]

        # If new usage is less than 50% of old usage, consider it a reset
        if old_tokens > 0 and new_tokens < (old_tokens * 0.5):
            return True

        return False

    def get_usage_summary(self, usage_data: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
        """
        Get a human-readable usage summary.

        Args:
            usage_data: Usage data dictionary

        Returns:
            Dictionary with usage summaries for each token type
        """
        summary = {}

        for token_type in ["input_tokens", "output_tokens", "total_tokens"]:
            used = usage_data["usage"].get(token_type, 0)
            limit = usage_data["limits"].get(token_type, 0)

            percentage = 0.0
            if limit > 0:
                percentage = round((used / limit) * 100, 2)

            summary[token_type] = {
                "used": used,
                "limit": limit,
                "percentage": percentage,
                "remaining": limit - used
            }

        return summary

    def get_last_usage(self) -> Optional[Dict[str, Any]]:
        """
        Get the last fetched usage data.

        Returns:
            Last usage data or None if no data has been fetched
        """
        return self._last_usage
