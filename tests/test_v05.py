import pytest

from cronnext.crontab import parse_crontab
from cronnext.expr import Cron, CronError


@pytest.mark.parametrize(
    "expr, message",
    [
        ("0 9 * * fri-sun", "range fri-sun in day of week field is backwards (Sunday is 0 here; write 5-7)"),
        ("0 22-2 * * *", "ranges don't wrap around; write 22-23,0-2"),
        ("0 0 1 nov-feb *", "write 11-12,1-2"),
        ("@dialy", "unknown macro '@dialy'; did you mean @daily?"),
        ("@REBOOT", "@reboot runs once when cron starts"),
        ("@every 5m", "@every is Go cron"),
        ("@nope", "use one of @yearly"),
        ("0 0 9 * * ?", "got 6: standard cron has no seconds field"),
        ("0 0 9 * * ? 2027", "got 7: standard cron has no seconds or year field"),
        ("0 9 1, 15 * *", "remove the space after the comma in 1,"),
        ("0 9 ? * mon", "'?' in the day of month field is Quartz syntax"),
        ("0 9 L * *", "'L' in the day of month field is a Quartz extension"),
        ("0 9 15W * *", "'15W'"),
        ("0 9 * * 5L", "'5L'"),
        ("0 9 * * 1#2", "'1#2'"),
        ("* * *", "expected 5 fields, got 3"),
    ],
)
def test_helpful_errors(expr, message):
    with pytest.raises(CronError) as info:
        Cron.parse(expr)
    assert message in str(info.value)


def test_valid_expressions_still_parse():
    assert Cron.parse("0 9 * * 5-7").weekdays == {5, 6, 0}
    assert Cron.parse("@Daily").hours == {0}


def test_crontab_lines_get_the_same_hints():
    _, errors = parse_crontab("0 9 1, * * run.sh\n@dialy backup\n")
    assert [e.message for e in errors] == [
        "empty item in day of month field (cron fields can't contain spaces)",
        "unknown macro '@dialy'; did you mean @daily?",
    ]
