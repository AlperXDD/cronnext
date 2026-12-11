"""Parse standard 5-field cron expressions."""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

MONTHS = {
    n: i
    for i, n in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1
    )
}
WEEKDAYS = {n: i for i, n in enumerate(["sun", "mon", "tue", "wed", "thu", "fri", "sat"])}

MACROS = {
    "@yearly": "0 0 1 1 *",
    "@annually": "0 0 1 1 *",
    "@monthly": "0 0 1 * *",
    "@weekly": "0 0 * * 0",
    "@daily": "0 0 * * *",
    "@midnight": "0 0 * * *",
    "@hourly": "0 * * * *",
}


class CronError(ValueError):
    pass


@dataclass(frozen=True)
class FieldSpec:
    name: str
    low: int
    high: int
    names: dict[str, int] | None = None


FIELDS = (
    FieldSpec("minute", 0, 59),
    FieldSpec("hour", 0, 23),
    FieldSpec("day of month", 1, 31),
    FieldSpec("month", 1, 12, MONTHS),
    FieldSpec("day of week", 0, 7, WEEKDAYS),  # 7 is also Sunday
)


_QUARTZ_RE = re.compile(r"\d*[LW]|LW|L-\d+|\d+#\d+", re.IGNORECASE)


def _value(token: str, spec: FieldSpec) -> int:
    if spec.names and token.lower() in spec.names:
        return spec.names[token.lower()]
    if token == "?":
        raise CronError(f"'?' in the {spec.name} field is Quartz syntax; standard cron uses *")
    if _QUARTZ_RE.fullmatch(token):
        raise CronError(
            f"{token!r} in the {spec.name} field is a Quartz extension (L, W, #) that standard cron "
            "doesn't support"
        )
    if not token.isdigit():
        raise CronError(f"invalid {spec.name} value {token!r}")
    value = int(token)
    if not spec.low <= value <= spec.high:
        raise CronError(f"{spec.name} value {value} out of range {spec.low}-{spec.high}")
    return value


def parse_field(text: str, spec: FieldSpec) -> frozenset[int]:
    values: set[int] = set()
    for part in text.split(","):
        if not part:
            hint = " (cron fields can't contain spaces)" if text.endswith(",") else ""
            raise CronError(f"empty item in {spec.name} field{hint}")
        base, _, step_text = part.partition("/")
        step = 1
        if step_text:
            if not step_text.isdigit() or int(step_text) == 0:
                raise CronError(f"invalid step {step_text!r} in {spec.name} field")
            step = int(step_text)
        if base == "*":
            lo, hi = spec.low, spec.high
        elif "-" in base:
            a, _, b = base.partition("-")
            lo, hi = _value(a, spec), _value(b, spec)
            if lo > hi:
                if spec.name == "day of week" and hi == 0:
                    hint = f"Sunday is 0 here; write {lo}-7"
                else:
                    hint = f"ranges don't wrap around; write {lo}-{spec.high},{spec.low}-{hi}"
                raise CronError(f"range {base} in {spec.name} field is backwards ({hint})")
        else:
            lo = _value(base, spec)
            hi = spec.high if step_text else lo
        values.update(range(lo, hi + 1, step))
    return frozenset(values)


@dataclass(frozen=True)
class Cron:
    source: str
    minutes: frozenset[int]
    hours: frozenset[int]
    days: frozenset[int]
    months: frozenset[int]
    weekdays: frozenset[int]
    day_restricted: bool  # day-of-month field was not '*'
    weekday_restricted: bool  # day-of-week field was not '*'

    @classmethod
    def parse(cls, text: str) -> Cron:
        source = text.strip()
        if source.startswith("@"):
            _check_macro(source)
        expanded = MACROS.get(source.lower(), source)
        parts = expanded.split()
        if len(parts) != 5:
            raise CronError(_field_count_message(parts))
        m, h, dom, mon, dow = (parse_field(p, s) for p, s in zip(parts, FIELDS))
        dow = frozenset(d % 7 for d in dow)
        return cls(
            source,
            m,
            h,
            dom,
            mon,
            dow,
            day_restricted=not parts[2].startswith("*"),
            weekday_restricted=not parts[4].startswith("*"),
        )


def _check_macro(source: str) -> None:
    """Explain the @words that aren't schedules.

    >>> _check_macro("@dialy")
    Traceback (most recent call last):
    cronnext.expr.CronError: unknown macro '@dialy'; did you mean @daily?
    """
    name = source.split()[0].lower()
    if name == "@reboot":
        raise CronError("@reboot runs once when cron starts; it has no next run time")
    if name == "@every":
        raise CronError("@every is Go cron (robfig/cron) syntax, not crontab; write e.g. */5 * * * *")
    if name not in MACROS:
        close = difflib.get_close_matches(name, [*MACROS, "@reboot"], n=1, cutoff=0.6)
        hint = f"; did you mean {close[0]}?" if close else f"; use one of {', '.join(MACROS)}"
        raise CronError(f"unknown macro {name!r}{hint}")


def _field_count_message(parts: list[str]) -> str:
    """Why an expression doesn't have 5 fields, when the cause is a common one.

    >>> _field_count_message("0 0 9 * * ?".split())
    'expected 5 fields, got 6: standard cron has no seconds field (Quartz/Spring syntax?); drop the first one'
    >>> _field_count_message("0 9 1, 15 * *".split())
    'expected 5 fields, got 6: remove the space after the comma in 1,'
    """
    n = len(parts)
    message = f"expected 5 fields, got {n}"
    split = next((p for p in parts[:-1] if p.endswith(",")), None)
    if split is not None and n > 5:
        return f"{message}: remove the space after the comma in {split}"
    if n == 6:
        return f"{message}: standard cron has no seconds field (Quartz/Spring syntax?); drop the first one"
    if n == 7:
        return f"{message}: standard cron has no seconds or year field (Quartz syntax?)"
    return message
