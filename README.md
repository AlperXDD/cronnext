# cronnext

[![CI](https://github.com/AlperXDD/cronnext/actions/workflows/ci.yml/badge.svg)](https://github.com/AlperXDD/cronnext/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-3776AB?logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/dependencies-0-success)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
![License](https://img.shields.io/badge/license-MIT-blue)

"When does this cron job actually run?" — `cronnext` answers that. It parses standard 5-field
cron expressions, explains them in plain English and lists the next run times. No dependencies.

```text
$ cronnext "0 9 * * mon-fri" -n 3
At 09:00 on Monday through Friday
  Thu 2026-12-10 09:00
  Fri 2026-12-11 09:00
  Mon 2026-12-14 09:00

$ cronnext "0 0 29 2 *" -n 2
At 00:00 on day 29 of the month in February
  Tue 2028-02-29 00:00
  Sun 2032-02-29 00:00
```

## Time zones and DST

Pass `--tz` with any IANA zone name. Times are matched on that zone's wall clock, and DST is
handled the way you would expect a scheduler to: a time that does not exist because clocks jump
forward is skipped, and a time that happens twice when clocks go back is reported once.

```text
$ cronnext "30 2 * * *" -n 3 --tz Europe/Berlin --from 2026-03-28T12:00
At 02:30
  Mon 2026-03-30 02:30 CEST
  Tue 2026-03-31 02:30 CEST
  Wed 2026-04-01 02:30 CEST
```

(There is no 02:30 in Berlin on 29 March 2026.) A naive `--from` is read in `--tz`; one with an
offset is converted into it. On Windows, install the time zone data with `pip install "cronnext[tz]"`.

## A whole crontab

`-c FILE` (or `-c -` for stdin) reads a crontab and lists what runs next, soonest first, all on
one clock. Broken lines are reported with their line number and make the exit code `2`, so it
doubles as a crontab linter in CI:

```text
$ crontab -l | cronnext -c - --tz Europe/Istanbul
-:8: hour value 25 out of range 0-23: 0 25 * * * /opt/app/cleanup.sh
next run              schedule          command
Fri 2026-12-11 12:30  */15 * * * *      /opt/app/sync.sh --quiet
Fri 2026-12-11 17:30  30 9 * * mon-fri  /opt/app/report.sh
Sat 2026-12-12 03:00  0 3 * * *         /opt/app/backup.sh
at reboot             @reboot           /opt/app/start.sh
```

`CRON_TZ=` lines apply to the jobs below them (the report above runs at 09:30 New York time),
`--system` reads `/etc/crontab`-style lines with a user column, and `MAILTO=`-style variables
and comments are skipped.

## Catching the classic mistakes

Some expressions are valid but rarely what anyone meant. cronnext prints a warning on stderr
(and a `warnings` list in JSON); `--strict` turns warnings into exit code `1`, so a crontab in
a repository can be checked in CI:

```text
$ cronnext "* 3 * * *" -n 2
warning: runs every minute from 03:00 to 03:59 (60 times a day); for once at 03:00 use '0 3 * * *'
Every minute from 03:00-03:59
  Sat 2026-12-12 03:00
  Sat 2026-12-12 03:01
$ cronnext -c jobs.cron --strict
jobs.cron:2: warning: day of month and day of week are both set, so it runs when EITHER matches (cron ORs them), not only when both do
jobs.cron:3: warning: */7 in the minute field doesn't divide 60: the gap from 56 back to 0 is 4, not 7
next run              schedule     command
Sat 2026-12-12 00:07  */7 * * * *  /usr/local/bin/poll
Sat 2026-12-12 04:00  0 4 * * *    /usr/local/bin/backup
Mon 2026-12-14 00:00  0 0 1 * MON  /usr/local/bin/invoice
```

It also warns when day 29/30/31 is skipped in shorter months, and when Feb 29 makes a job run
once every four years. `lint(Cron.parse(...))` returns the same warnings in Python.

## Syntax from other schedulers

Expressions copied from Quartz, Spring, AWS or Go cron look almost right and fail on a real
crontab. Instead of a bare "invalid value", cronnext says what the syntax is and what to write:

```text
$ cronnext "0 0 9 * * ?"
cronnext: expected 5 fields, got 6: standard cron has no seconds field (Quartz/Spring syntax?); drop the first one
$ cronnext "0 9 * * fri-sun"
cronnext: range fri-sun in day of week field is backwards (Sunday is 0 here; write 5-7)
$ cronnext "@dialy"
cronnext: unknown macro '@dialy'; did you mean @daily?
$ cronnext "0 9 L * *"
cronnext: 'L' in the day of month field is a Quartz extension (L, W, #) that standard cron doesn't support
```

The same messages show up per line with `-c`, so a pasted Quartz schedule in a crontab is caught
before cron silently ignores the line.

## Did it run? `--prev`

`--prev` lists the most recent past run times instead, for an expression or a whole crontab:

```text
$ cronnext "0 3 * * *" --prev -n 3
At 03:00
  Fri 2026-12-11 03:00
  Thu 2026-12-10 03:00
  Wed 2026-12-09 03:00
```

## JSON output

```text
$ cronnext "0 9 * * mon-fri" -n 2 --tz America/New_York --from 2026-12-10T10:00 -f json
{
  "expression": "0 9 * * mon-fri",
  "description": "At 09:00 on Monday through Friday",
  "timezone": "America/New_York",
  "runs": [
    "2026-12-11T09:00:00-05:00",
    "2026-12-14T09:00:00-05:00"
  ]
}
```

Exit codes: `0` ok, `1` the schedule never runs (e.g. `0 0 31 4 *`), `2` invalid expression,
time or zone.

## Supported syntax

| Field | Values | |
| --- | --- | --- |
| minute | 0–59 | |
| hour | 0–23 | |
| day of month | 1–31 | |
| month | 1–12 or `jan`–`dec` | |
| day of week | 0–7 or `sun`–`sat` | 0 and 7 are Sunday |

Each field accepts `*`, lists `1,15`, ranges `9-17`, steps `*/15`, `9-17/2`, `5/20`, and the
macros `@yearly @monthly @weekly @daily @hourly`.

When **both** day-of-month and day-of-week are restricted, a day matches if **either** does —
the classic Vixie cron behaviour that surprises people (`0 0 13 * fri` is "every 13th and every
Friday", not "Friday the 13th").

## Library

```python
from datetime import datetime
from cronnext import Cron, next_runs, matches, describe

cron = Cron.parse("*/15 9-17 * * mon-fri")
describe(cron)  # 'Every 15 minutes ... on Monday through Friday'
list(next_runs(cron, datetime.now(), 4))
matches(cron, datetime(2026, 12, 10, 9, 45))  # True
```

Timezone-aware start times keep their `tzinfo`; times are computed on the wall clock.
Impossible schedules such as `0 0 31 4 *` (April 31st) return no runs instead of looping forever.

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT
