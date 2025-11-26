# Known Issues and Limitations

## 1. Anthropic Usage API Not Available

**Status**: Anthropic does not currently provide a public API endpoint for usage tracking.

**Impact**: The daemon cannot automatically fetch token usage from Anthropic's API.

**Current Workaround Options**:

### Option A: Mock Testing (Development)
For testing the daemon logic without real API calls:

```python
# In monitor.py, you can temporarily mock the response
def fetch_usage(self) -> Dict[str, Any]:
    # Mock data for testing
    return {
        "usage": {
            "input_tokens": 50000,
            "output_tokens": 30000,
            "total_tokens": 80000
        },
        "limits": {
            "input_tokens": 100000,
            "output_tokens": 50000,
            "total_tokens": 150000
        }
    }
```

### Option B: Parse Claude Code Logs (Recommended)
Instead of using the API, parse Claude Code's logs or cache to extract token usage:

1. Claude Code stores request/response data
2. Parse the logs to sum token usage
3. Track against known rate limits

### Option C: Manual Threshold File
Create a simple file-based system:

```bash
# Create a usage file that you update manually or via another script
echo "85" > ~/.claude/usage_percentage.txt

# Daemon reads this file instead of API
```

### Option D: Wait for Anthropic API
Monitor Anthropic's API documentation for when usage endpoints become available:
- https://docs.anthropic.com/en/api

## 2. Alternative: Header-Based Rate Limit Tracking

If you're using Claude Code directly, you could:
1. Modify the daemon to monitor rate limit headers from actual API requests
2. Claude Code likely receives `x-ratelimit-*` headers
3. Parse these headers instead of calling a usage endpoint

## 3. Current Recommendation

For production use right now:
1. **Monitor Claude Code's behavior** - Watch for rate limit errors
2. **Set conservative thresholds** - Switch proactively before hitting limits
3. **Manual switching** - Use the CLI to switch manually when needed:
   ```bash
   claude-monitor --config config/claude-switcher.yaml switch bedrock
   ```

## Future Improvements

When Anthropic adds a usage API:
1. Update `monitor.py` with the correct endpoint
2. Update tests to use the real endpoint structure
3. All existing code will work as designed

## Testing the Daemon Without Usage API

You can still test all other functionality:

```bash
# Test configuration switching (works perfectly)
claude-monitor --config config/claude-switcher.yaml switch bedrock
claude-monitor --config config/claude-switcher.yaml switch anthropic

# Test status display
claude-monitor --config config/claude-switcher.yaml status

# Test backup management
claude-monitor --config config/claude-switcher.yaml backups
```

## Contributing

If you know of an Anthropic usage API endpoint or alternative approach, please open an issue or PR!
