"""Turn a Cron into a short English description."""

from __future__ import annotations

from .expr import Cron

_MONTH_NAMES = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
_DAY_NAMES = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


def _join(items: list[str]) -> str:
    if len(items) <= 2:
        return " and ".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _step(values: frozenset[int], low: int, high: int) -> int | None:
    ordered = sorted(values)
    if len(ordered) < 2 or ordered[0] != low:
        return None
    step = ordered[1] - ordered[0]
    if ordered == list(range(low, high + 1, step)):
        return step
    return None


def _ranges(values: frozenset[int]) -> list[tuple[int, int]]:
    ordered = sorted(values)
    out: list[tuple[int, int]] = []
    for v in ordered:
        if out and v == out[-1][1] + 1:
            out[-1] = (out[-1][0], v)
        else:
            out.append((v, v))
    return out


def _named(values: frozenset[int], names: list[str], offset: int) -> str:
    parts = []
    for a, b in _ranges(values):
        if b - a >= 2:
            parts.append(f"{names[a - offset]} through {names[b - offset]}")
        else:
            parts.extend(names[v - offset] for v in range(a, b + 1))
    return _join(parts)


def describe(cron: Cron) -> str:
    mins, hours = cron.minutes, cron.hours
    if len(mins) == 60 and len(hours) == 24:
        time = "every minute"
    elif len(hours) == 24 and (s := _step(mins, 0, 59)) and s > 1:
        time = f"every {s} minutes"
    elif len(hours) == 24 and len(mins) == 1:
        (m,) = mins
        time = f"every hour at minute {m}"
    elif len(mins) == 1 and len(hours) <= 6:
        (m,) = mins
        time = "at " + _join([f"{h:02d}:{m:02d}" for h in sorted(hours)])
    elif len(mins) == 1 and (s := _step(hours, 0, 23)):
        (m,) = mins
        time = f"at minute {m} every {s} hours"
    else:
        minute_list = _join([str(x) for x in sorted(mins)])
        hour_list = _join([str(h) for h in sorted(hours)])
        time = f"at minutes {minute_list} past hours {hour_list}"

    day_parts = []
    if cron.day_restricted:
        day_parts.append("on day " + _join([str(d) for d in sorted(cron.days)]) + " of the month")
    if cron.weekday_restricted:
        day_parts.append("on " + _named(cron.weekdays, _DAY_NAMES, 0))
    days = " or ".join(day_parts)

    month = "" if len(cron.months) == 12 else "in " + _named(cron.months, _MONTH_NAMES, 1)
    text = " ".join(p for p in (time, days, month) if p)
    return text[0].upper() + text[1:]
