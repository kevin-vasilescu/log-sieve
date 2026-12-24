# log-sieve

Mine log files into message templates, count and rank them, and diff two logs to find new, vanished and spiking templates.

> Responsible use: logs can contain secrets and personal data. Reports show templates and at most one masked example per template, never raw lines. Masking is rule-based and incomplete, so review outputs before sharing. The tool is a heuristic and can merge unrelated messages or split related ones.

Zero runtime dependencies, Python 3.11+, offline, no telemetry.

## Install

```
pip install git+https://github.com/kevin-vasilescu/log-sieve.git
```

## Quickstart

Output below was captured from the fixtures in `tests/fixtures/small`.

```
$ logsieve mask 10.0.0.1 id=42 bob@example.com
10.0.0.1 -> <IP>
id=42 -> id=<NUM>
bob@example.com -> <EMAIL>

$ logsieve mine tests/fixtures/small/a.log
9 parsed lines, 1 unparsed, 4 templates. Top: user <NUM> logged in from <IP> (3).

  1  INFO       3  0.3333  user <NUM> logged in from <IP>
  2  ERROR      3  0.3333  db timeout after <NUM> s on shard <NUM>
  3  WARN       2  0.2222  cache miss <*> region <*>
  4  INFO       1  0.1111  user <NUM> logged out

$ logsieve diff tests/fixtures/small/a.log tests/fixtures/small/b.log --fail-on-new-error
NEW 1  SPIKE 1  GONE 2  DROP 1  STABLE 0

NEW    ERROR     0 -> 1     0.0000 -> 0.1667  disk full on volume /dev/sda1
SPIKE  ERROR     3 -> 4     0.3333 -> 0.6667  db timeout after <NUM> s on shard <NUM>
GONE   WARN      2 -> 0     0.2222 -> 0.0000  cache miss <*> region <*>
GONE   INFO      1 -> 0     0.1111 -> 0.0000  user <NUM> logged out
DROP   INFO      3 -> 1     0.3333 -> 0.1667  user <NUM> logged in from <IP>
(exit code 3)
```

## How it works

Every whitespace-separated token is masked: UUIDs, IPv4 addresses, hex values, numbers and e-mails become placeholders, and `key=value` tokens keep the key. Lines are then grouped by level, token count and first token. A line joins the most similar existing template when at least 60 percent of positions match (a `<*>` wildcard matches anything). Differing positions become `<*>`.

The boundary is inclusive: `cache miss key=abc123 region eu` and `cache miss key=def456 region us` match 3 of 5 positions, exactly 0.6, so they merge. With `--threshold 0.61` they stay separate and the fixture yields 5 templates.

## CI gate

```
logsieve diff baseline.log candidate.log --fail-on-new-error
```

Exit code 3 means a new ERROR template appeared.

## Python API

```python
from pathlib import Path
from log_sieve import diff_results, mine_files

a = mine_files([Path("a.log")])
b = mine_files([Path("b.log")])
for row in diff_results(a, b):
    print(row.category, row.template)
```

## CLI

| Command | Purpose |
| --- | --- |
| `logsieve mine LOG [LOG ...]` | Mine templates. Options: `--threshold`, `--keep-emails`, `--top`, `--min-count`, `--format text/md/json/csv`, `--out`, `--out-dir`, `--formats` |
| `logsieve diff A B` | Compare two logs. Adds `--fail-on-new-error` |
| `logsieve mask TOKEN...` | Show the mask of each token |
| `logsieve validate LOG` | Count parsed and unparsed lines |

Exit codes: 0 success, 1 data error, 2 usage error, 3 new-error gate.

## Limitations

- Fixed line format: `<ISO timestamp> <DEBUG|INFO|WARN|ERROR> <message>`.
- No multi-line stack trace grouping.
- Clustering is order dependent.
- The similarity threshold is a heuristic.
- Positional matching cannot align messages with different token counts.
- Masking is incomplete.
- Templates are compared by exact string between logs.

## Status

This release contains the core only. Not yet included: HTML reports, SVG charts, per-template pages, sample services, composite GitHub Action, generated docs and a demo site. Lint (ruff) and type checks (mypy) have not been run on this code.

## Roadmap

Custom line formats, multi-line events, Drain parse-tree depth, HTML and SVG reports.

## License

MIT
