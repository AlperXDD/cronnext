import io
import json
from datetime import datetime

import pytest

from cronnext import Cron, parse_crontab, prev_runs
from cronnext.cli import main

CRONTAB = """\
# backups
MAILTO=ops@example.com
*/15 * * * * /opt/app/sync.sh --quiet
0 3 * * * /opt/app/backup.sh  # nightly
@reboot /opt/app/start.sh
CRON_TZ=America/New_York
30 9 * * mon-fri /opt/app/report.sh
61 * * * * broken
@hourly
"""


def test_parse_crontab_jobs_and_errors():
    jobs, errors = parse_crontab(CRONTAB)
    assert [(j.lineno, j.schedule) for j in jobs] == [
        (3, "*/15 * * * *"),
        (4, "0 3 * * *"),
        (5, "@reboot"),
        (7, "30 9 * * mon-fri"),
    ]
    assert jobs[1].command == "/opt/app/backup.sh  # nightly"
    assert jobs[2].cron is None
    assert jobs[3].timezone == "America/New_York" and jobs[0].timezone is None
    assert [(e.lineno, e.message) for e in errors] == [
        (8, "minute value 61 out of range 0-59"),
        (9, "expected a schedule and a command"),
    ]


def test_system_crontab_has_user_field():
    jobs, errors = parse_crontab("17 * * * * root cd / && run-parts /etc/cron.hourly\n", system=True)
    assert not errors
    assert (jobs[0].user, jobs[0].command) == ("root", "cd / && run-parts /etc/cron.hourly")
    _, errors = parse_crontab("17 * * * * root\n", system=True)
    assert errors[0].message == "expected a schedule, a user and a command"


def test_prev_runs_newest_first():
    cron = Cron.parse("0 3 * * *")
    runs = list(prev_runs(cron, datetime(2026, 12, 11, 2, 0), 2))
    assert runs == [datetime(2026, 12, 10, 3, 0), datetime(2026, 12, 9, 3, 0)]
    # a start exactly on a run time is excluded, like next_runs
    assert next(prev_runs(cron, datetime(2026, 12, 11, 3, 0))) == datetime(2026, 12, 10, 3, 0)


def test_prev_runs_never():
    assert list(prev_runs(Cron.parse("0 0 31 2 *"), datetime(2026, 1, 1), 1)) == []


def run(argv, stdin=""):
    out = io.StringIO()
    import sys

    old = sys.stdin
    sys.stdin = io.StringIO(stdin)
    try:
        code = main(argv, out=out)
    finally:
        sys.stdin = old
    return code, out.getvalue().splitlines()


def test_cli_crontab_table(capsys):
    code, lines = run(["-c", "-", "--from", "2026-12-11T09:20:00+00:00", "--tz", "UTC"], CRONTAB)
    assert code == 2  # the broken lines are reported
    assert lines == [
        "next run              schedule          command",
        "Fri 2026-12-11 09:30  */15 * * * *      /opt/app/sync.sh --quiet",
        "Fri 2026-12-11 14:30  30 9 * * mon-fri  /opt/app/report.sh",
        "Sat 2026-12-12 03:00  0 3 * * *         /opt/app/backup.sh  # nightly",
        "at reboot             @reboot           /opt/app/start.sh",
    ]
    err = capsys.readouterr().err
    assert "-:8: minute value 61 out of range 0-59: 61 * * * * broken" in err


def test_cli_crontab_json_prev(tmp_path):
    path = tmp_path / "crontab"
    path.write_text("0 3 * * * backup\n", encoding="utf-8")
    code, lines = run(["-c", str(path), "--prev", "-f", "json", "--from", "2026-12-11T10:00:00"])
    data = json.loads("\n".join(lines))
    assert code == 0 and data["errors"] == []
    assert data["jobs"][0]["previous"] == "2026-12-11T03:00:00"


def test_cli_expression_prev():
    code, lines = run(["0 3 * * *", "--prev", "-n", "2", "--from", "2026-12-11T10:00"])
    assert code == 0 and lines[1:] == ["  Fri 2026-12-11 03:00", "  Thu 2026-12-10 03:00"]


@pytest.mark.parametrize("argv", [[], ["* * * * *", "-c", "x"]])
def test_cli_needs_exactly_one_source(argv):
    with pytest.raises(SystemExit):
        run(argv)
