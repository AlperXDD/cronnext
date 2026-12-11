import io
import json

import pytest

from cronnext import Cron, lint
from cronnext.cli import main


@pytest.mark.parametrize(
    "expr, fragment",
    [
        ("* 3 * * *", "every minute from 03:00 to 03:59"),
        ("* 9-17 * * *", "540 times a day"),
        ("0 0 1 * MON", "runs when EITHER matches"),
        ("0 0 31 * *", "skipped in months without day 31: Feb, Apr, Jun, Sep, Nov"),
        ("0 0 30 * *", "without day 30: Feb"),
        ("0 0 29 2 *", "leap years"),
        ("*/7 * * * *", "gap from 56 back to 0 is 4"),
        ("0 */5 * * *", "gap from 20 back to 0 is 4"),
    ],
)
def test_warnings(expr, fragment):
    warnings = lint(Cron.parse(expr))
    assert len(warnings) == 1 and fragment in warnings[0]


@pytest.mark.parametrize(
    "expr",
    [
        "0 0 * * *",
        "*/15 * * * *",
        "*/20 */6 * * *",
        "@hourly",
        "0 9 * * mon-fri",
        "0 0 1,31 * *",
        "* * * * *",
    ],
)
def test_no_warnings(expr):
    assert lint(Cron.parse(expr)) == []


def run(*argv):
    out = io.StringIO()
    return main(list(argv), out=out), out.getvalue()


def test_cli_prints_warning_to_stderr_and_strict_fails(capsys):
    code, out = run("* 3 * * *", "-n", "1", "--from", "2026-12-12 00:00")
    assert code == 0 and "03:00" in out
    assert "warning: runs every minute" in capsys.readouterr().err
    assert run("* 3 * * *", "-n", "1", "--strict")[0] == 1
    assert run("0 3 * * *", "-n", "1", "--strict")[0] == 0


def test_cli_json_has_warnings():
    code, out = run("0 0 31 * *", "-n", "1", "-f", "json", "--from", "2026-12-12 00:00")
    assert code == 0
    assert json.loads(out)["warnings"][0].startswith("skipped in months")


def test_crontab_warnings_have_line_numbers(tmp_path, capsys):
    tab = tmp_path / "tab"
    tab.write_text("0 4 * * * backup\n* 2 * * * report\n", encoding="utf-8")
    code, _ = run("-c", str(tab), "--from", "2026-12-12 00:00")
    assert code == 0
    assert f"{tab}:2: warning: runs every minute" in capsys.readouterr().err
    assert run("-c", str(tab), "--strict")[0] == 1
