"""cronlens: parse 5-field cron expressions, explain them, and list upcoming runs."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta

MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
DAYS = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July",
               "August", "September", "October", "November", "December"]
DAY_NAMES = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]

# (name, min, max, aliases)
FIELDS = [
    ("minute", 0, 59, {}),
    ("hour", 0, 23, {}),
    ("day-of-month", 1, 31, {}),
    ("month", 1, 12, {n: i + 1 for i, n in enumerate(MONTHS)}),
    ("day-of-week", 0, 7, {n: i for i, n in enumerate(DAYS)}),
]
SHORTCUTS = {
    "@yearly": "0 0 1 1 *", "@annually": "0 0 1 1 *", "@monthly": "0 0 1 * *",
    "@weekly": "0 0 * * 0", "@daily": "0 0 * * *", "@midnight": "0 0 * * *",
    "@hourly": "0 * * * *",
}


class CronError(ValueError):
    """Raised for malformed cron expressions."""


def _value(text: str, name: str, lo: int, hi: int, aliases: dict[str, int]) -> int:
    token = text.upper()
    if token in aliases:
        return aliases[token]
    if not token.isdigit():
        raise CronError(f"{name}: invalid value {text!r}")
    n = int(token)
    if not lo <= n <= hi:
        raise CronError(f"{name}: {n} out of range {lo}-{hi}")
    return n


def parse_field(text: str, index: int) -> frozenset[int]:
    """Expand one field into the set of values it matches."""
    name, lo, hi, aliases = FIELDS[index]
    values: set[int] = set()
    for part in text.split(","):
        base, _, step_text = part.partition("/")
        step = 1
        if step_text:
            if not step_text.isdigit() or int(step_text) == 0:
                raise CronError(f"{name}: invalid step {step_text!r}")
            step = int(step_text)
        if base == "*":
            start, end = lo, hi
        elif "-" in base:
            a, _, b = base.partition("-")
            start = _value(a, name, lo, hi, aliases)
            end = _value(b, name, lo, hi, aliases)
            if start > end:
                raise CronError(f"{name}: reversed range {base!r}")
        else:
            start = _value(base, name, lo, hi, aliases)
            end = hi if step_text else start
        values.update(range(start, end + 1, step))
    if index == 4:  # both 0 and 7 mean Sunday
        values = {v % 7 for v in values}
    return frozenset(values)


@dataclass(frozen=True)
class CronExpr:
    minutes: frozenset[int]
    hours: frozenset[int]
    days: frozenset[int]
    months: frozenset[int]
    weekdays: frozenset[int]
    dom_star: bool
    dow_star: bool
    source: str

    @classmethod
    def parse(cls, text: str) -> "CronExpr":
        text = SHORTCUTS.get(text.strip().lower(), text)
        parts = text.split()
        if len(parts) != 5:
            raise CronError(f"expected 5 fields, got {len(parts)}")
        sets = [parse_field(p, i) for i, p in enumerate(parts)]
        return cls(*sets, parts[2].startswith("*"), parts[4].startswith("*"), " ".join(parts))

    def _day_matches(self, dt: datetime) -> bool:
        dom = dt.day in self.days
        dow = (dt.weekday() + 1) % 7 in self.weekdays  # Python Monday=0 -> cron Sunday=0
        # Vixie cron: when both day fields are restricted, either may match.
        if not self.dom_star and not self.dow_star:
            return dom or dow
        return dom and dow

    def matches(self, dt: datetime) -> bool:
        return (dt.minute in self.minutes and dt.hour in self.hours
                and dt.month in self.months and self._day_matches(dt))

    def next_after(self, start: datetime) -> datetime:
        """First matching minute strictly after `start`, skipping whole days/hours when possible."""
        dt = start.replace(second=0, microsecond=0) + timedelta(minutes=1)
        limit = start + timedelta(days=366 * 8)  # covers Feb 29 gaps
        while dt <= limit:
            if dt.month not in self.months or not self._day_matches(dt):
                dt = (dt + timedelta(days=1)).replace(hour=0, minute=0)
            elif dt.hour not in self.hours:
                dt = (dt + timedelta(hours=1)).replace(minute=0)
            elif dt.minute not in self.minutes:
                dt += timedelta(minutes=1)
            else:
                return dt
        raise CronError("expression never matches a real date")

    def upcoming(self, start: datetime, count: int) -> list[datetime]:
        runs: list[datetime] = []
        while len(runs) < count:
            start = self.next_after(start)
            runs.append(start)
        return runs


def _describe(values: frozenset[int], lo: int, hi: int, names: list[str] | None, offset: int = 0) -> str:
    label = (lambda v: names[v - offset]) if names else str
    if len(values) == hi - lo + 1:
        return "every value"
    return ", ".join(label(v) for v in sorted(values))


def explain(expr: CronExpr) -> str:
    """Return a short human-readable description."""
    if len(expr.minutes) == 60:
        when = "every minute" if len(expr.hours) == 24 else \
            f"every minute during hour(s) {_describe(expr.hours, 0, 23, None)}"
    elif len(expr.hours) == 24:
        when = f"at minute(s) {_describe(expr.minutes, 0, 59, None)} of every hour"
    else:
        times = [f"{h:02d}:{m:02d}" for h in sorted(expr.hours) for m in sorted(expr.minutes)]
        if len(times) <= 6:
            when = "at " + ", ".join(times)
        else:
            when = (f"at minute(s) {_describe(expr.minutes, 0, 59, None)} "
                    f"during hour(s) {_describe(expr.hours, 0, 23, None)}")
    extra = []
    if not expr.dom_star:
        extra.append("on day(s) " + _describe(expr.days, 1, 31, None) + " of the month")
    if not expr.dow_star:
        extra.append("on " + _describe(expr.weekdays, 0, 6, DAY_NAMES))
    text = when
    if len(extra) == 2:
        text += " " + " or ".join(extra)
    elif extra:
        text += " " + extra[0]
    if len(expr.months) < 12:
        text += " in " + _describe(expr.months, 1, 12, MONTH_NAMES, 1)
    return text


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Explain a cron expression and show its next runs.")
    ap.add_argument("expression", help='e.g. "*/15 9-17 * * MON-FRI" or "@daily"')
    ap.add_argument("-n", "--count", type=int, default=5, help="number of upcoming runs")
    ap.add_argument("--from", dest="start", help="start time, ISO format (default: now)")
    args = ap.parse_args(argv)
    try:
        expr = CronExpr.parse(args.expression)
        start = datetime.fromisoformat(args.start) if args.start else datetime.now()
        runs = expr.upcoming(start, args.count)
    except (CronError, ValueError) as err:
        print(f"error: {err}")
        return 1
    print(f"Expression: {expr.source}\nMeaning:    {explain(expr)}\nNext runs:")
    for run in runs:
        print(f"  {run:%a %Y-%m-%d %H:%M}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
