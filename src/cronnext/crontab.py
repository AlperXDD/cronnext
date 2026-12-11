"""Read whole crontab files: jobs, environment lines and per-line errors."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .expr import Cron, CronError

_ENV_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\s*=")


@dataclass(frozen=True)
class Job:
    lineno: int
    schedule: str
    command: str
    cron: Cron | None  # None for @reboot
    user: str | None = None  # system crontabs (/etc/crontab, cron.d) name a user
    timezone: str | None = None  # from a preceding CRON_TZ= / TZ= line


@dataclass(frozen=True)
class LineError:
    lineno: int
    line: str
    message: str


def parse_crontab(text: str, *, system: bool = False) -> tuple[list[Job], list[LineError]]:
    """Parse a crontab. With `system`, each job has a user field after the schedule.

    >>> jobs, errors = parse_crontab("MAILTO=ops\\n*/5 * * * * run.sh --fast\\n@daily backup\\n61 * * * * x")
    >>> [(j.schedule, j.command) for j in jobs]
    [('*/5 * * * *', 'run.sh --fast'), ('@daily', 'backup')]
    >>> errors[0].lineno, errors[0].message
    (4, 'minute value 61 out of range 0-59')
    """
    jobs: list[Job] = []
    errors: list[LineError] = []
    zone: str | None = None
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if _ENV_RE.match(line):
            name, _, value = line.partition("=")
            if name.strip() in ("CRON_TZ", "TZ"):
                zone = value.strip().strip("\"'") or None
            continue
        fields = line.split()
        width = 1 if line.startswith("@") else 5
        needed = width + (2 if system else 1)
        if len(fields) < needed:
            what = "a schedule, a user and a command" if system else "a schedule and a command"
            errors.append(LineError(lineno, raw, f"expected {what}"))
            continue
        schedule = " ".join(fields[:width])
        user = fields[width] if system else None
        command = line.split(None, width + (1 if system else 0))[-1]
        if schedule.lower() == "@reboot":
            jobs.append(Job(lineno, schedule, command, None, user, zone))
            continue
        try:
            cron = Cron.parse(schedule)
        except CronError as exc:
            errors.append(LineError(lineno, raw, str(exc)))
            continue
        jobs.append(Job(lineno, schedule, command, cron, user, zone))
    return jobs, errors
