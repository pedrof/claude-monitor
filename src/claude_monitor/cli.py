"""Command-line interface for Claude Monitor."""

import sys
import argparse
import logging
from pathlib import Path
from typing import Optional

from claude_monitor.daemon import ClaudeMonitorDaemon
from claude_monitor.config import Config, ConfigLoadError, ConfigValidationError
from claude_monitor.monitor import UsageMonitor, MonitorError
from claude_monitor.switcher import ConfigSwitcher, SwitcherError


DEFAULT_CONFIG_PATH = "/etc/claude-monitor/config.yaml"


def setup_logging(verbose: bool = False):
    """Setup logging for CLI."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(levelname)s: %(message)s'
    )


def cmd_start(args):
    """Start the daemon."""
    try:
        daemon = ClaudeMonitorDaemon(args.config)

        if args.foreground:
            print(f"Starting Claude Monitor in foreground mode...")
            print(f"Press Ctrl+C to stop")
            daemon.run()
        else:
            # For production, use python-daemon
            import daemon as daemon_lib
            from daemon import pidfile

            pid_file = args.pid_file or "/var/run/claude-monitor.pid"

            with daemon_lib.DaemonContext(
                pidfile=pidfile.TimeoutPIDLockFile(pid_file),
                working_directory='/',
                umask=0o002,
            ):
                daemon.run()

    except (ConfigLoadError, ConfigValidationError) as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Failed to start daemon: {e}", file=sys.stderr)
        sys.exit(1)


def cmd_status(args):
    """Show daemon status."""
    try:
        config = Config.load(args.config)

        # Create temporary daemon instance to check status
        daemon = ClaudeMonitorDaemon(args.config)
        status = daemon.get_status()

        print("Claude Monitor Status")
        print("=" * 50)
        print(f"Current Provider: {status['current_provider']}")
        print(f"Primary Service:  {status['primary_service']}")
        print(f"Check Interval:   {status['check_interval']}s")
        print()
        print("Thresholds:")
        print(f"  Switch:  {status['thresholds']['switch_threshold']}%")
        print(f"  Restore: {status['thresholds']['restore_threshold']}%")

        if 'last_usage' in status:
            print()
            print("Last Usage Check:")
            usage = status['last_usage']['total_tokens']
            print(f"  Used:      {usage['used']:,} tokens")
            print(f"  Limit:     {usage['limit']:,} tokens")
            print(f"  Usage:     {usage['percentage']:.2f}%")
            print(f"  Remaining: {usage['remaining']:,} tokens")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def cmd_switch(args):
    """Manually switch provider."""
    try:
        config = Config.load(args.config)
        switcher = ConfigSwitcher(config.claude_code_config)

        current = switcher.get_current_provider()
        print(f"Current provider: {current}")

        if args.dry_run:
            print(f"[DRY RUN] Would switch to: {args.provider}")
            return

        if current == args.provider:
            print(f"Already using {args.provider}, no switch needed")
            return

        print(f"Switching to {args.provider}...")

        if args.provider == "anthropic":
            creds = config.get_anthropic_credentials()
            switcher.switch_to_anthropic(creds)
        elif args.provider == "bedrock":
            creds = config.get_bedrock_credentials()
            switcher.switch_to_bedrock(creds)
        else:
            print(f"Unknown provider: {args.provider}", file=sys.stderr)
            sys.exit(1)

        print(f"Successfully switched to {args.provider}")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def cmd_check(args):
    """Check current API usage."""
    try:
        config = Config.load(args.config)

        anthropic_creds = config.get_anthropic_credentials()
        monitor = UsageMonitor(
            api_key=anthropic_creds["api_key"],
            api_base=anthropic_creds["api_base"]
        )

        print("Fetching usage data...")
        usage_data = monitor.fetch_usage()
        summary = monitor.get_usage_summary(usage_data)

        print()
        print("Token Usage Summary")
        print("=" * 50)

        for token_type in ["input_tokens", "output_tokens", "total_tokens"]:
            if token_type in summary:
                info = summary[token_type]
                print(f"\n{token_type.replace('_', ' ').title()}:")
                print(f"  Used:      {info['used']:,}")
                print(f"  Limit:     {info['limit']:,}")
                print(f"  Usage:     {info['percentage']:.2f}%")
                print(f"  Remaining: {info['remaining']:,}")

        # Check thresholds
        percentage = monitor.calculate_usage_percentage(usage_data)
        switch_threshold = config.thresholds['switch_threshold']
        restore_threshold = config.thresholds['restore_threshold']

        print()
        print("Threshold Status:")
        if percentage >= switch_threshold:
            print(f"  ⚠️  ABOVE SWITCH THRESHOLD ({switch_threshold}%)")
        elif percentage < restore_threshold:
            print(f"  ✓  Below restore threshold ({restore_threshold}%)")
        else:
            print(f"  ✓  Within normal range")

    except MonitorError as e:
        print(f"Monitor error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def cmd_backups(args):
    """List available backups."""
    try:
        config = Config.load(args.config)
        switcher = ConfigSwitcher(config.claude_code_config)

        backups = switcher.list_backups()

        if not backups:
            print("No backups found")
            return

        print(f"Found {len(backups)} backup(s):")
        print()

        for backup in backups:
            # Extract timestamp from filename
            filename = Path(backup).name
            print(f"  {filename}")

        if args.restore:
            if args.restore >= len(backups):
                print(f"Invalid backup index: {args.restore}", file=sys.stderr)
                sys.exit(1)

            backup_to_restore = backups[args.restore]
            print()
            print(f"Restoring from: {Path(backup_to_restore).name}")

            if not args.yes:
                response = input("Continue? [y/N]: ")
                if response.lower() != 'y':
                    print("Aborted")
                    return

            switcher.rollback(backup_to_restore)
            print("✓ Backup restored successfully")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Claude API Monitor - Automatically switch between Anthropic and AWS Bedrock"
    )

    parser.add_argument(
        '-c', '--config',
        default=DEFAULT_CONFIG_PATH,
        help=f'Configuration file path (default: {DEFAULT_CONFIG_PATH})'
    )

    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Enable verbose output'
    )

    subparsers = parser.add_subparsers(dest='command', help='Available commands')

    # Start command
    start_parser = subparsers.add_parser('start', help='Start the daemon')
    start_parser.add_argument(
        '-f', '--foreground',
        action='store_true',
        help='Run in foreground (don\'t daemonize)'
    )
    start_parser.add_argument(
        '--pid-file',
        help='PID file path (default: /var/run/claude-monitor.pid)'
    )
    start_parser.set_defaults(func=cmd_start)

    # Status command
    status_parser = subparsers.add_parser('status', help='Show daemon status')
    status_parser.set_defaults(func=cmd_status)

    # Switch command
    switch_parser = subparsers.add_parser('switch', help='Manually switch provider')
    switch_parser.add_argument(
        'provider',
        choices=['anthropic', 'bedrock'],
        help='Provider to switch to'
    )
    switch_parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Show what would be done without making changes'
    )
    switch_parser.set_defaults(func=cmd_switch)

    # Check command
    check_parser = subparsers.add_parser('check', help='Check current API usage')
    check_parser.set_defaults(func=cmd_check)

    # Backups command
    backups_parser = subparsers.add_parser('backups', help='List and restore backups')
    backups_parser.add_argument(
        '--restore',
        type=int,
        metavar='INDEX',
        help='Restore backup at index (0 = most recent)'
    )
    backups_parser.add_argument(
        '-y', '--yes',
        action='store_true',
        help='Skip confirmation prompt'
    )
    backups_parser.set_defaults(func=cmd_backups)

    args = parser.parse_args()

    setup_logging(args.verbose)

    if not hasattr(args, 'func'):
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == '__main__':
    main()
