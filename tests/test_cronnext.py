import io
from datetime import datetime, timedelta, timezone

import pytest

from cronnext import Cron, CronError, describe, matches, next_run, next_runs
from cronnext.cli import main

T0 = datetime(2026, 12, 10, 6, 21)  # a Thursday


def runs(expr, n=3, start=T0):
    return [d.strftime("%Y-%m-%d %H:%M") for d in next_runs(Cron.parse(expr), start, n)]


def test_parse_fields():
    c = Cron.parse("*/15 9-17 1,15 jan-mar mon-fri")
    assert c.minutes == {0, 15, 30, 45}
    assert c.hours == set(range(9, 18))
    assert c.days == {1, 15}
    assert c.months == {1, 2, 3}
    assert c.weekdays == {1, 2, 3, 4, 5}


def test_sunday_as_7_and_step_from_value():
    assert Cron.parse("0 0 * * 7").weekdays == {0}
    assert Cron.parse("5/20 * * * *").minutes == {5, 25, 45}


def test_macros():
    assert Cron.parse("@daily").hours == {0}
    assert Cron.parse("@hourly").minutes == {0}


@pytest.mark.parametrize(
    "expr, message",
    [
        ("* * * *", "expected 5 fields"),
        ("60 * * * *", "out of range"),
        ("* * * * foo", "invalid day of week"),
        ("*/0 * * * *", "invalid step"),
        ("5-1 * * * *", "backwards"),
        ("1,,2 * * * *", "empty item"),
    ],
)
def test_parse_errors(expr, message):
    with pytest.raises(CronError, match=message):
        Cron.parse(expr)


def test_next_runs_basic():
    assert runs("*/30 * * * *") == ["2026-12-10 06:30", "2026-12-10 07:00", "2026-12-10 07:30"]


def test_strictly_after_start():
    assert runs("21 6 * * *", 1) == ["2026-12-11 06:21"]


def test_weekdays_skip_weekend_and_same_day_counts():
    assert runs("0 9 * * mon-fri", 3) == ["2026-12-10 09:00", "2026-12-11 09:00", "2026-12-14 09:00"]


def test_dom_or_dow_when_both_restricted():
    # 13th of the month OR any Friday
    assert runs("0 0 13 * fri", 3) == ["2026-12-11 00:00", "2026-12-13 00:00", "2026-12-18 00:00"]


def test_leap_day_and_impossible_date():
    assert runs("0 0 29 2 *", 1) == ["2028-02-29 00:00"]
    assert next_run(Cron.parse("0 0 31 4 *"), T0) is None


def test_month_rollover_and_tz_kept():
    tz = timezone(timedelta(hours=3))
    (d,) = next_runs(Cron.parse("0 0 1 * *"), T0.replace(tzinfo=tz), 1)
    assert d == datetime(2027, 1, 1, tzinfo=tz)


def test_matches():
    c = Cron.parse("*/5 6 * * thu")
    assert matches(c, datetime(2026, 12, 10, 6, 20))
    assert not matches(c, datetime(2026, 12, 10, 6, 21))


@pytest.mark.parametrize(
    "expr, text",
    [
        ("* * * * *", "Every minute"),
        ("*/15 * * * *", "Every 15 minutes"),
        ("30 * * * *", "Every hour at minute 30"),
        ("0 9 * * mon-fri", "At 09:00 on Monday through Friday"),
        ("0 8,20 1 * *", "At 08:00 and 20:00 on day 1 of the month"),
        ("0 0 * jun-aug sun", "At 00:00 on Sunday in June through August"),
        ("0 */6 * * *", "At 00:00, 06:00, 12:00 and 18:00"),
    ],
)
def test_describe(expr, text):
    assert describe(Cron.parse(expr)) == text


def test_cli(capsys):
    out = io.StringIO()
    assert main(["0 9 * * mon-fri", "-n", "2", "--from", "2026-12-10T06:21"], out=out) == 0
    assert out.getvalue().splitlines() == [
        "At 09:00 on Monday through Friday",
        "  Thu 2026-12-10 09:00",
        "  Fri 2026-12-11 09:00",
    ]
    assert main(["0 0 31 4 *", "--from", "2026-01-01"], out=io.StringIO()) == 1
    assert main(["bad"], out=io.StringIO()) == 2
