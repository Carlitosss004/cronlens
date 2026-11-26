# cronlens

A tiny, dependency-free Python CLI that explains a 5-field cron expression and lists its next run times.

Cron syntax is easy to get subtly wrong (`0 0 13 * FRI` runs on the 13th *and* every Friday, not just Friday the 13th). cronlens parses the expression the way Vixie cron does and shows exactly when it will fire.

## Install / run

Requires Python 3.9+. No dependencies; just run the single file:

```
python3 cronlens.py "*/20 9-17 * * MON-FRI" -n 4 --from 2026-11-26T12:00
```

```
Expression: */20 9-17 * * MON-FRI
Meaning:    at minute(s) 0, 20, 40 during hour(s) 9, 10, 11, 12, 13, 14, 15, 16, 17 on Monday, Tuesday, Wednesday, Thursday, Friday
Next runs:
  Thu 2026-11-26 12:20
  Thu 2026-11-26 12:40
  Thu 2026-11-26 13:00
  Thu 2026-11-26 13:20
```

Supports `*`, lists, ranges, steps (`*/5`, `10-30/5`), month/day names, `7` as Sunday, and `@hourly`/`@daily`/`@weekly`/`@monthly`/`@yearly`.

## Tests

```
pip install pytest
python3 -m pytest
```

## Design

Each field is expanded into a `frozenset` of allowed values. To find the next run, `next_after` walks forward but skips a whole day when the day or month does not match, and a whole hour when the hour does not match, so even rare schedules like Feb 29 resolve instantly. When both day-of-month and day-of-week are restricted, either may match (classic cron semantics).

## License

MIT


---
<sub>Part of my daily project series, built autonomously with Ponos and Claude Code.</sub>
