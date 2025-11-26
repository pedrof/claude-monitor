"""Tests for API usage monitoring."""

import os
import json
import tempfile
import time
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from threading import Thread
import pytest


class MockAnthropicAPIHandler(BaseHTTPRequestHandler):
    """Mock HTTP handler for Anthropic API responses."""

    # Class variable to store response data
    response_data = None
    response_code = 200
    call_count = 0

    def do_GET(self):
        """Handle GET request."""
        MockAnthropicAPIHandler.call_count += 1

        self.send_response(MockAnthropicAPIHandler.response_code)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()

        if MockAnthropicAPIHandler.response_data:
            self.wfile.write(json.dumps(MockAnthropicAPIHandler.response_data).encode())

    def log_message(self, format, *args):
        """Suppress log messages."""
        pass


def start_mock_server(port=8899):
    """Start a mock HTTP server in a background thread."""
    server = HTTPServer(('localhost', port), MockAnthropicAPIHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.1)  # Give server time to start
    return server


def test_fetch_usage_success():
    """Test successful fetching of usage data from API."""
    from claude_monitor.monitor import UsageMonitor

    # Start mock server
    MockAnthropicAPIHandler.response_data = {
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
    MockAnthropicAPIHandler.response_code = 200

    server = start_mock_server()

    try:
        monitor = UsageMonitor(
            api_key="test-key",
            api_base="http://localhost:8899"
        )

        usage = monitor.fetch_usage()

        assert usage is not None
        assert usage["usage"]["total_tokens"] == 8000
        assert usage["limits"]["total_tokens"] == 150000
    finally:
        server.shutdown()


def test_calculate_usage_percentage():
    """Test calculation of usage percentage."""
    from claude_monitor.monitor import UsageMonitor

    monitor = UsageMonitor(api_key="test-key", api_base="http://localhost:8899")

    usage_data = {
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

    percentage = monitor.calculate_usage_percentage(usage_data)

    # 8000 / 150000 = 5.33%
    assert abs(percentage - 5.33) < 0.01


def test_check_threshold_not_exceeded():
    """Test threshold check when usage is below threshold."""
    from claude_monitor.monitor import UsageMonitor

    monitor = UsageMonitor(api_key="test-key", api_base="http://localhost:8899")

    usage_data = {
        "usage": {
            "total_tokens": 8000
        },
        "limits": {
            "total_tokens": 150000
        }
    }

    # 8000/150000 = 5.33%, which is below 90%
    assert not monitor.is_threshold_exceeded(usage_data, threshold=90)


def test_check_threshold_exceeded():
    """Test threshold check when usage exceeds threshold."""
    from claude_monitor.monitor import UsageMonitor

    monitor = UsageMonitor(api_key="test-key", api_base="http://localhost:8899")

    usage_data = {
        "usage": {
            "total_tokens": 140000
        },
        "limits": {
            "total_tokens": 150000
        }
    }

    # 140000/150000 = 93.33%, which exceeds 90%
    assert monitor.is_threshold_exceeded(usage_data, threshold=90)


def test_check_threshold_at_boundary():
    """Test threshold check at exact boundary."""
    from claude_monitor.monitor import UsageMonitor

    monitor = UsageMonitor(api_key="test-key", api_base="http://localhost:8899")

    usage_data = {
        "usage": {
            "total_tokens": 135000
        },
        "limits": {
            "total_tokens": 150000
        }
    }

    # 135000/150000 = 90%, which equals threshold (should trigger)
    assert monitor.is_threshold_exceeded(usage_data, threshold=90)


def test_api_error_handling():
    """Test handling of API errors."""
    from claude_monitor.monitor import UsageMonitor, MonitorError

    # Set up server to return error
    MockAnthropicAPIHandler.response_code = 500
    MockAnthropicAPIHandler.response_data = {"error": "Internal server error"}

    server = start_mock_server(port=8898)

    try:
        monitor = UsageMonitor(
            api_key="test-key",
            api_base="http://localhost:8898",
            max_retries=1,
            retry_backoff=0.1
        )

        with pytest.raises(MonitorError):
            monitor.fetch_usage()
    finally:
        server.shutdown()


def test_retry_logic():
    """Test retry logic with exponential backoff."""
    from claude_monitor.monitor import UsageMonitor

    # Set up server to fail initially
    MockAnthropicAPIHandler.response_code = 500
    MockAnthropicAPIHandler.call_count = 0

    server = start_mock_server(port=8897)

    try:
        monitor = UsageMonitor(
            api_key="test-key",
            api_base="http://localhost:8897",
            max_retries=3,
            retry_backoff=0.1
        )

        start_time = time.time()

        try:
            monitor.fetch_usage()
        except:
            pass

        elapsed = time.time() - start_time

        # Should have made 3 retry attempts
        # With backoff of 0.1 after attempt 0, 0.2 after attempt 1 = 0.3 seconds minimum
        # (No wait after the final attempt)
        assert MockAnthropicAPIHandler.call_count == 3
        assert elapsed >= 0.3
    finally:
        server.shutdown()


def test_usage_reset_detection():
    """Test detection of usage reset (new billing period)."""
    from claude_monitor.monitor import UsageMonitor

    monitor = UsageMonitor(api_key="test-key", api_base="http://localhost:8899")

    # First reading: high usage
    old_usage = {
        "usage": {
            "total_tokens": 140000
        },
        "limits": {
            "total_tokens": 150000
        }
    }

    # Second reading: usage reset (much lower)
    new_usage = {
        "usage": {
            "total_tokens": 5000
        },
        "limits": {
            "total_tokens": 150000
        }
    }

    assert monitor.has_usage_reset(old_usage, new_usage)


def test_usage_no_reset():
    """Test that gradual decrease doesn't trigger reset detection."""
    from claude_monitor.monitor import UsageMonitor

    monitor = UsageMonitor(api_key="test-key", api_base="http://localhost:8899")

    # First reading
    old_usage = {
        "usage": {
            "total_tokens": 100000
        },
        "limits": {
            "total_tokens": 150000
        }
    }

    # Second reading: slightly higher (normal usage)
    new_usage = {
        "usage": {
            "total_tokens": 105000
        },
        "limits": {
            "total_tokens": 150000
        }
    }

    assert not monitor.has_usage_reset(old_usage, new_usage)


def test_get_usage_summary():
    """Test getting a human-readable usage summary."""
    from claude_monitor.monitor import UsageMonitor

    monitor = UsageMonitor(api_key="test-key", api_base="http://localhost:8899")

    usage_data = {
        "usage": {
            "input_tokens": 50000,
            "output_tokens": 40000,
            "total_tokens": 90000
        },
        "limits": {
            "input_tokens": 100000,
            "output_tokens": 100000,
            "total_tokens": 150000
        }
    }

    summary = monitor.get_usage_summary(usage_data)

    assert "total_tokens" in summary
    assert summary["total_tokens"]["used"] == 90000
    assert summary["total_tokens"]["limit"] == 150000
    assert summary["total_tokens"]["percentage"] == 60.0
    assert summary["input_tokens"]["used"] == 50000
    assert summary["output_tokens"]["used"] == 40000


def test_connection_timeout():
    """Test handling of connection timeout."""
    from claude_monitor.monitor import UsageMonitor, MonitorError

    # Use a non-routable IP to trigger timeout
    monitor = UsageMonitor(
        api_key="test-key",
        api_base="http://10.255.255.1:9999",
        max_retries=1,
        retry_backoff=0.1,
        timeout=0.5
    )

    with pytest.raises(MonitorError):
        monitor.fetch_usage()


def test_invalid_json_response():
    """Test handling of invalid JSON in API response."""
    from claude_monitor.monitor import UsageMonitor, MonitorError

    class InvalidJSONHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b"Invalid JSON {{{")

        def log_message(self, format, *args):
            pass

    server = HTTPServer(('localhost', 8896), InvalidJSONHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.1)

    try:
        monitor = UsageMonitor(
            api_key="test-key",
            api_base="http://localhost:8896",
            max_retries=1
        )

        with pytest.raises(MonitorError):
            monitor.fetch_usage()
    finally:
        server.shutdown()
