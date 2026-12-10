import io
import json
from datetime import datetime

import pytest

from cronnext import Cron, next_runs
from cronnext.cli import main

zoneinfo = pytest.importorskip("zoneinfo")
try:
    BERLIN = zoneinfo.ZoneInfo("Europe/Berlin")
except zoneinfo.ZoneInfoNotFoundError:  # pragma: no cover - Windows without tzdata
    pytest.skip("no time zone data", allow_module_level=True)


def test_spring_forward_gap_is_skipped():
    # 2026-03-29: clocks in Berlin jump from 02:00 to 03:00, so 02:30 does not exist that night
    runs = list(next_runs(Cron.parse("30 2 * * *"), datetime(2026, 3, 28, 12, 0, tzinfo=BERLIN), 2))
    assert [r.strftime("%m-%d %H:%M %Z") for r in runs] == ["03-30 02:30 CEST", "03-31 02:30 CEST"]
    assert all(r.strftime("%m-%d") != "03-29" for r in runs)


def test_fall_back_hour_runs_once():
    # 2026-10-25: 02:00-03:00 happens twice in Berlin; a 02:15 job is reported once that day
    runs = list(next_runs(Cron.parse("15 2 * * *"), datetime(2026, 10, 24, 12, 0, tzinfo=BERLIN), 2))
    assert [r.strftime("%m-%d %H:%M %Z") for r in runs] == ["10-25 02:15 CEST", "10-26 02:15 CET"]


def test_cli_tz_and_json():
    out = io.StringIO()
    args = ["0 9 * * mon-fri", "-n", "2", "--tz", "Europe/Berlin", "--from", "2026-12-10T10:00", "-f", "json"]
    assert main(args, out=out) == 0
    data = json.loads(out.getvalue())
    assert data["description"] == "At 09:00 on Monday through Friday"
    assert data["runs"] == ["2026-12-11T09:00:00+01:00", "2026-12-14T09:00:00+01:00"]


def test_cli_converts_aware_start_into_zone():
    out = io.StringIO()
    # 08:30 UTC is 09:30 in Berlin, so today's 09:00 run has already passed
    main(["0 9 * * *", "-n", "1", "--tz", "Europe/Berlin", "--from", "2026-12-10T08:30+00:00"], out=out)
    assert out.getvalue().splitlines()[1].strip() == "Fri 2026-12-11 09:00 CET"


def test_cli_unknown_zone(capsys):
    assert main(["@daily", "--tz", "Mars/Olympus"], out=io.StringIO()) == 2
    assert "unknown time zone" in capsys.readouterr().err


def test_never_runs_json():
    out = io.StringIO()
    assert main(["0 0 31 4 *", "-f", "json", "--from", "2026-01-01T00:00"], out=out) == 1
    assert json.loads(out.getvalue())["runs"] == []
