import argparse
import asyncio
import sys
from collections.abc import Sequence
from contextlib import suppress
from pathlib import Path

from netbackup.app import run_once, serve
from netbackup.config import ConfigError, load_settings
from netbackup.logging_setup import configure_logging
from netbackup.models import Status


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="netbackup")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("run", "start the scheduler and the Telegram bot"),
        ("once", "run a single backup and exit"),
        ("check", "validate the configuration file"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("-c", "--config", type=Path, default=Path("config.yaml"))
        if name == "once":
            command.add_argument("devices", nargs="*")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        settings = load_settings(args.config)
    except ConfigError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return 2

    if args.command == "check":
        print(f"configuration is valid: {len(settings.devices)} devices")
        return 0

    configure_logging(settings.logging)

    if args.command == "run":
        with suppress(KeyboardInterrupt):
            asyncio.run(serve(settings))
        return 0

    known = {device.name for device in settings.devices}
    unknown = [name for name in args.devices if name not in known]
    if unknown:
        print(f"unknown devices: {', '.join(unknown)}", file=sys.stderr)
        return 2
    outcomes = asyncio.run(run_once(settings, args.devices))
    return 1 if any(outcome.status is Status.FAILED for outcome in outcomes) else 0
