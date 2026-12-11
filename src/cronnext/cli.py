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
from .crontab import Job, parse_crontab
from .describe import describe
from .expr import Cron, CronError
from .lint import lint
from .schedule import next_runs, prev_runs


def main(argv: Sequence[str] | None = None, out: TextIO | None = None) -> int:
    out = out or sys.stdout
    p = argparse.ArgumentParser(
        prog="cronnext", description="Explain a cron expression and list its next run times."
    )
    p.add_argument("expression", nargs="?", help='e.g. "*/15 9-17 * * mon-fri" or @daily')
    p.add_argument(
        "-c",
        "--crontab",
        metavar="FILE",
        help="read a whole crontab ('-' for stdin, e.g. crontab -l | cronnext -c -) and list its jobs",
    )
    p.add_argument("--system", action="store_true", help="crontab lines have a user field (/etc/crontab)")
    p.add_argument("--prev", action="store_true", help="show the most recent past runs instead")
    p.add_argument("-n", "--count", type=int, default=5, help="how many run times to show (default: 5)")
    p.add_argument("--from", dest="start", help="start time, ISO format (default: now)")
    p.add_argument("--tz", help="IANA time zone to compute in, e.g. Europe/Istanbul (default: local)")
    p.add_argument(
        "-f", "--format", choices=("text", "json"), default="text", help="output format (default: text)"
    )
    p.add_argument(
        "--strict", action="store_true", help="exit 1 when an expression gets a warning (for CI checks)"
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = p.parse_args(argv)
    if (args.expression is None) == (args.crontab is None):
        p.error("give either an expression or --crontab FILE")

    try:
        zone = _zone(args.tz)
        start = _start(args.start, zone)
        if args.crontab:
            return _crontab(args, start, out)
        cron = Cron.parse(args.expression)
    except (CronError, ValueError, OSError) as exc:
        print(f"cronnext: {exc}", file=sys.stderr)
        return 2

    search = prev_runs if args.prev else next_runs
    runs = list(search(cron, start, args.count))
    warnings = lint(cron)
    warned = 1 if args.strict and warnings else 0
    if args.format == "json":
        payload = {
            "expression": args.expression,
            "description": describe(cron),
            "warnings": warnings,
            "timezone": args.tz,
            "direction": "previous" if args.prev else "next",
            "runs": [when.isoformat() for when in runs],
        }
        print(json.dumps(payload, indent=2), file=out)
        return warned if runs else 1

    print(describe(cron), file=out)
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)
    if not runs:
        print("never runs", file=out)
        return 1
    fmt = "%a %Y-%m-%d %H:%M %Z" if zone else "%a %Y-%m-%d %H:%M"
    for when in runs:
        print(f"  {when.strftime(fmt)}", file=out)
    return warned


def _crontab(args: argparse.Namespace, start: datetime, out: TextIO) -> int:
    if args.crontab == "-":
        text = sys.stdin.read()
    else:
        with open(args.crontab, encoding="utf-8") as fh:
            text = fh.read()
    jobs, errors = parse_crontab(text, system=args.system)
    for err in errors:
        print(f"{args.crontab}:{err.lineno}: {err.message}: {err.line.strip()}", file=sys.stderr)

    warning_count = 0
    for job in jobs:
        for warning in lint(job.cron) if job.cron is not None else []:
            warning_count += 1
            print(f"{args.crontab}:{job.lineno}: warning: {warning}", file=sys.stderr)

    search = prev_runs if args.prev else next_runs
    rows: list[tuple[datetime | None, Job]] = []
    for job in jobs:
        when = None
        if job.cron is not None:
            job_start = start.astimezone(_zone(job.timezone)) if job.timezone else start
            when = next(search(job.cron, job_start, 1), None)
            if when is not None and job.timezone and start.tzinfo is not None:
                when = when.astimezone(start.tzinfo)  # one clock for the whole table
        rows.append((when, job))

    def order(row: tuple[datetime | None, Job]) -> tuple[bool, float]:
        # soonest (or most recent) first; @reboot and never-running jobs last
        when = row[0]
        if when is None:
            return (True, 0.0)
        return (False, -when.timestamp() if args.prev else when.timestamp())

    rows.sort(key=order)
    key = "previous" if args.prev else "next"
    if args.format == "json":
        payload = {
            "jobs": [
                {
                    "line": job.lineno,
                    "schedule": job.schedule,
                    "command": job.command,
                    "user": job.user,
                    "timezone": job.timezone,
                    "description": describe(job.cron) if job.cron else "at reboot",
                    "warnings": lint(job.cron) if job.cron else [],
                    key: when.isoformat() if when else None,
                }
                for when, job in rows
            ],
            "errors": [{"line": e.lineno, "message": e.message} for e in errors],
        }
        print(json.dumps(payload, indent=2), file=out)
        return 2 if errors else (1 if args.strict and warning_count else 0)

    table = []
    for when, job in rows:
        label = when.strftime("%a %Y-%m-%d %H:%M") if when else ("at reboot" if job.cron is None else "never")
        who = f"{job.user}  " if job.user else ""
        table.append((label, job.schedule, who + job.command))
    if not table:
        print("no jobs", file=out)
        return 2 if errors else (1 if args.strict and warning_count else 0)
    w1 = max(len(r[0]) for r in [*table, ("last run", "", "")])
    w2 = max(len(r[1]) for r in [*table, ("", "schedule", "")])
    heading = "last run" if args.prev else "next run"
    print(f"{heading:<{w1}}  {'schedule':<{w2}}  command", file=out)
    for label, schedule, command in table:
        print(f"{label:<{w1}}  {schedule:<{w2}}  {command}", file=out)
    return 2 if errors else (1 if args.strict and warning_count else 0)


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
