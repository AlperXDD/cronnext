"""Parse standard 5-field cron expressions."""

from __future__ import annotations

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


def _value(token: str, spec: FieldSpec) -> int:
    if spec.names and token.lower() in spec.names:
        return spec.names[token.lower()]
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
            raise CronError(f"empty item in {spec.name} field")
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
                raise CronError(f"range {base} in {spec.name} field is backwards")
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
        expanded = MACROS.get(source.lower(), source)
        parts = expanded.split()
        if len(parts) != 5:
            raise CronError(f"expected 5 fields, got {len(parts)}")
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
