"""Compute matching times for a Cron expression."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime, timedelta, timezone, tzinfo

from .expr import Cron

MAX_YEARS = 8  # leap-day schedules like "0 0 29 2 *" need up to 8 years


def day_matches(cron: Cron, d: date) -> bool:
    if d.month not in cron.months:
        return False
    dom_ok = d.day in cron.days
    dow_ok = (d.isoweekday() % 7) in cron.weekdays
    # Vixie cron rule: if both fields are restricted, either may match.
    if cron.day_restricted and cron.weekday_restricted:
        return dom_ok or dow_ok
    return dom_ok and dow_ok


def matches(cron: Cron, when: datetime) -> bool:
    return when.minute in cron.minutes and when.hour in cron.hours and day_matches(cron, when.date())


def exists(when: datetime) -> bool:
    """False for wall-clock times skipped by a DST jump (e.g. 02:30 on a spring-forward night)."""
    if when.tzinfo is None:
        return True
    tz: tzinfo = when.tzinfo
    roundtrip = when.astimezone(timezone.utc).astimezone(tz)
    return roundtrip.replace(tzinfo=None) == when.replace(tzinfo=None)


def next_runs(cron: Cron, start: datetime, count: int = 1) -> Iterator[datetime]:
    """Yield up to `count` run times strictly after `start` (seconds are dropped).

    Timezone-aware datetimes keep their tzinfo and times are matched on the wall clock.
    Local times that do not exist because of a DST jump are skipped; times that occur twice
    when clocks go back are reported once (the first occurrence)."""
    current = start.replace(second=0, microsecond=0) + timedelta(minutes=1)
    limit = start + timedelta(days=366 * MAX_YEARS)
    hours = sorted(cron.hours)
    minutes = sorted(cron.minutes)
    produced = 0
    day = current.date()
    while produced < count:
        if datetime.combine(day, datetime.min.time(), start.tzinfo) > limit:
            return
        if day_matches(cron, day):
            for h in hours:
                for m in minutes:
                    candidate = datetime(day.year, day.month, day.day, h, m, tzinfo=start.tzinfo)
                    if candidate < current or not exists(candidate):
                        continue
                    yield candidate
                    produced += 1
                    if produced >= count:
                        return
        day += timedelta(days=1)


def next_run(cron: Cron, start: datetime) -> datetime | None:
    return next(next_runs(cron, start, 1), None)


def prev_runs(cron: Cron, start: datetime, count: int = 1) -> Iterator[datetime]:
    """Yield up to `count` run times strictly before `start`, newest first.

    Same wall-clock and DST rules as `next_runs`; handy for "did the 03:00 job run?".
    """
    current = start.replace(second=0, microsecond=0)
    if current == start:
        current -= timedelta(minutes=1)
    limit = start - timedelta(days=366 * MAX_YEARS)
    hours = sorted(cron.hours, reverse=True)
    minutes = sorted(cron.minutes, reverse=True)
    produced = 0
    day = current.date()
    while produced < count:
        if datetime.combine(day, datetime.max.time(), start.tzinfo) < limit:
            return
        if day_matches(cron, day):
            for h in hours:
                for m in minutes:
                    candidate = datetime(day.year, day.month, day.day, h, m, tzinfo=start.tzinfo)
                    if candidate > current or not exists(candidate):
                        continue
                    yield candidate
                    produced += 1
                    if produced >= count:
                        return
        day -= timedelta(days=1)
