"""Warnings for cron expressions that are valid but probably not what was meant."""

from __future__ import annotations

from .expr import FIELDS, MACROS, Cron

_SHORT_MONTH_DAYS = {29: (2,), 30: (2,), 31: (2, 4, 6, 9, 11)}


def lint(cron: Cron) -> list[str]:
    """Return human-readable warnings; an empty list means nothing looks suspicious.

    >>> lint(Cron.parse("* 3 * * *"))
    ["runs every minute from 03:00 to 03:59 (60 times a day); for once at 03:00 use '0 3 * * *'"]
    >>> lint(Cron.parse("0 0 * * *"))
    []
    """
    parts = MACROS.get(cron.source.lower(), cron.source).split()
    minute, hour, dom, _month, dow = parts
    warnings: list[str] = []

    if minute == "*" and hour != "*":
        hours = sorted(cron.hours)
        first = hours[0]
        if len(hours) == 1:
            warnings.append(
                f"runs every minute from {first:02d}:00 to {first:02d}:59 (60 times a day); "
                f"for once at {first:02d}:00 use '0 {hour} {dom} {parts[3]} {dow}'"
            )
        else:
            warnings.append(
                f"runs every minute during {len(hours)} hours ({60 * len(hours)} times a day); "
                f"for once an hour use '0 {hour} {dom} {parts[3]} {dow}'"
            )

    if cron.day_restricted and cron.weekday_restricted:
        warnings.append(
            "day of month and day of week are both set, so it runs when EITHER matches "
            "(cron ORs them), not only when both do"
        )

    if cron.day_restricted and not cron.weekday_restricted:
        skipped = sorted(
            {m for d in cron.days if d in _SHORT_MONTH_DAYS for m in _SHORT_MONTH_DAYS[d]} & cron.months
        )
        if skipped and not any(d < 29 for d in cron.days):
            names = ", ".join(_month_name(m) for m in skipped)
            months_left = len(cron.months) - len([m for m in skipped if all(_short(m, d) for d in cron.days)])
            if months_left:
                warnings.append(f"skipped in months without day {_days(cron.days)}: {names}")

    if cron.days == frozenset({29}) and cron.months == frozenset({2}) and not cron.weekday_restricted:
        warnings.append("Feb 29 only exists in leap years, so this runs once every four years")

    for text, spec, values in zip(parts[:2], FIELDS[:2], (cron.minutes, cron.hours)):
        step = _wrapping_step(text)
        if step:
            ordered = sorted(values)
            wrap_gap = spec.high + 1 - ordered[-1] + ordered[0]
            if wrap_gap != step:
                warnings.append(
                    f"*/{step} in the {spec.name} field doesn't divide {spec.high + 1}: the gap from "
                    f"{ordered[-1]} back to {ordered[0]} is {wrap_gap}, not {step}"
                )
    return warnings


def _wrapping_step(text: str) -> int | None:
    if text.startswith("*/") and text[2:].isdigit():
        return int(text[2:])
    return None


def _short(month: int, day: int) -> bool:
    return day in _SHORT_MONTH_DAYS and month in _SHORT_MONTH_DAYS[day]


def _days(days: frozenset[int]) -> str:
    return "/".join(str(d) for d in sorted(days))


def _month_name(month: int) -> str:
    return ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][month - 1]
