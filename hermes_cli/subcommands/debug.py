"""``hermes debug`` subcommand parser.

Xinyuan: debug uploads are removed with telemetry. ``hermes debug share`` prints the
report + full logs locally (the old --local behaviour); --nous/--expire/--yes and the
``delete`` subcommand are gone.
"""

from __future__ import annotations

import argparse
from typing import Callable


def build_debug_parser(subparsers, *, cmd_debug: Callable) -> None:
    """Attach the ``debug`` subcommand to ``subparsers``."""
    debug_parser = subparsers.add_parser(
        "debug", help="Debug tools — print the debug report and logs locally",
        description="Debug utilities for Xinyuan. Use 'hermes debug share' to "
        "print the debug report (versions, config key names, error counts) and "
        "full redacted logs on this machine. Nothing is uploaded anywhere.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Examples:
    hermes debug share              Print the debug report + full logs locally
    hermes debug share --lines 500  Scan/include more log lines
""")
    debug_sub = debug_parser.add_subparsers(dest="debug_command")
    share_parser = debug_sub.add_parser(
        "share", help="Print the debug report + full logs locally")
    share_parser.add_argument(
        "--lines", type=int, default=200,
        help="Log lines per file included verbatim (redacted) in the report (default: 200)")
    share_parser.add_argument(
        "--local", action="store_true", help="Print the report locally (the only mode; kept for compatibility)")
    share_parser.add_argument(
        "--no-redact", action="store_true",
        help="Disable secret redaction of the logs printed with --local (default: redact).")
    debug_parser.set_defaults(func=cmd_debug)
