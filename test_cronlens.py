from datetime import datetime

import pytest

from cronlens import CronError, CronExpr, explain, main, parse_field


def test_field_forms():
    assert parse_field("*/20", 0) == {0, 20, 40}
    assert parse_field("1-5,10", 1) == {1, 2, 3, 4, 5, 10}
    assert parse_field("10-20/5", 0) == {10, 15, 20}
    assert parse_field("5/30", 0) == {5, 35}
    assert parse_field("MON-WED", 4) == {1, 2, 3}
    assert parse_field("7", 4) == {0}


@pytest.mark.parametrize("bad", ["60 * * * *", "* * * *", "*/0 * * * *", "5-1 * * * *", "x * * * *"])
def test_invalid(bad):
    with pytest.raises(CronError):
        CronExpr.parse(bad)


def test_next_runs_weekday_hours():
    e = CronExpr.parse("30 9 * * MON-FRI")
    runs = e.upcoming(datetime(2026, 11, 27, 10, 0), 3)  # Friday
    assert runs == [datetime(2026, 11, 30, 9, 30), datetime(2026, 12, 1, 9, 30),
                    datetime(2026, 12, 2, 9, 30)]


def test_strictly_after():
    e = CronExpr.parse("0 0 * * *")
    assert e.next_after(datetime(2026, 1, 1, 0, 0)) == datetime(2026, 1, 2, 0, 0)


def test_dom_or_dow_semantics():
    e = CronExpr.parse("0 0 13 * FRI")
    runs = e.upcoming(datetime(2026, 11, 1), 3)
    assert runs[0] == datetime(2026, 11, 6)  # a Friday, not the 13th
    assert datetime(2026, 11, 13) in e.upcoming(datetime(2026, 11, 1), 3)


def test_leap_day():
    e = CronExpr.parse("0 12 29 2 *")
    assert e.next_after(datetime(2026, 3, 1)) == datetime(2028, 2, 29, 12, 0)


def test_shortcut_and_explain():
    assert CronExpr.parse("@hourly").minutes == {0}
    assert explain(CronExpr.parse("*/15 * * * *")).startswith("at minute(s) 0, 15, 30, 45")
    assert explain(CronExpr.parse("0 9 * * MON-FRI")) == "at 09:00 on Monday, Tuesday, Wednesday, Thursday, Friday"


def test_cli(capsys):
    assert main(["0 0 1 1 *", "-n", "2", "--from", "2026-06-01T00:00"]) == 0
    out = capsys.readouterr().out
    assert "Fri 2027-01-01 00:00" in out and "Sat 2028-01-01 00:00" in out
    assert main(["bad"]) == 1
