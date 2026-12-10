"""cronnext command line."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import datetime, tzinfo
from typing import TextIO
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import __version__
from .describe import describe
from .expr import Cron, CronError
from .schedule import next_runs


def main(argv: Sequence[str] | None = None, out: TextIO | None = None) -> int:
    out = out or sys.stdout
    p = argparse.ArgumentParser(
        prog="cronnext", description="Explain a cron expression and list its next run times."
    )
    p.add_argument("expression", help='e.g. "*/15 9-17 * * mon-fri" or @daily')
    p.add_argument("-n", "--count", type=int, default=5, help="how many run times to show (default: 5)")
    p.add_argument("--from", dest="start", help="start time, ISO format (default: now)")
    p.add_argument("--tz", help="IANA time zone to compute in, e.g. Europe/Istanbul (default: local)")
    p.add_argument(
        "-f", "--format", choices=("text", "json"), default="text", help="output format (default: text)"
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = p.parse_args(argv)

    try:
        cron = Cron.parse(args.expression)
        zone = _zone(args.tz)
        start = _start(args.start, zone)
    except (CronError, ValueError) as exc:
        print(f"cronnext: {exc}", file=sys.stderr)
        return 2

    runs = list(next_runs(cron, start, args.count))
    if args.format == "json":
        payload = {
            "expression": args.expression,
            "description": describe(cron),
            "timezone": args.tz,
            "runs": [when.isoformat() for when in runs],
        }
        print(json.dumps(payload, indent=2), file=out)
        return 0 if runs else 1

    print(describe(cron), file=out)
    if not runs:
        print("never runs", file=out)
        return 1
    fmt = "%a %Y-%m-%d %H:%M %Z" if zone else "%a %Y-%m-%d %H:%M"
    for when in runs:
        print(f"  {when.strftime(fmt)}", file=out)
    return 0


def _zone(name: str | None) -> tzinfo | None:
    if not name:
        return None
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        hint = " (on Windows: pip install tzdata)" if sys.platform == "win32" else ""
        raise ValueError(f"unknown time zone {name!r}{hint}") from None


def _start(text: str | None, zone: tzinfo | None) -> datetime:
    if text is None:
        return datetime.now(zone) if zone else datetime.now().astimezone()
    start = datetime.fromisoformat(text)
    if zone is None:
        return start
    # a naive --from is read as wall-clock time in --tz; an aware one is converted
    return start.replace(tzinfo=zone) if start.tzinfo is None else start.astimezone(zone)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
