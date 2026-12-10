"""cronnext command line."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from datetime import datetime
from typing import TextIO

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
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = p.parse_args(argv)

    try:
        cron = Cron.parse(args.expression)
        start = datetime.fromisoformat(args.start) if args.start else datetime.now().astimezone()
    except (CronError, ValueError) as exc:
        print(f"cronnext: {exc}", file=sys.stderr)
        return 2

    print(describe(cron), file=out)
    runs = list(next_runs(cron, start, args.count))
    if not runs:
        print("never runs", file=out)
        return 1
    for when in runs:
        print(f"  {when:%a %Y-%m-%d %H:%M}", file=out)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
