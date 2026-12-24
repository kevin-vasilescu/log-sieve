"""Command-line interface."""

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from log_sieve import __version__, report
from log_sieve.diff import diff_results
from log_sieve.mask import mask_token
from log_sieve.mine import MineResult, mine_files

FORMATS = ("text", "md", "json", "csv")
EXT = {"text": "txt", "md": "md", "json": "json", "csv": "csv"}


class _Usage(Exception):
    pass


def _threshold(value: str) -> float:
    try:
        t = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("threshold must be a number") from exc
    if not 0 < t <= 1:
        raise argparse.ArgumentTypeError("threshold must be in (0, 1]")
    return t


def _top(value: str) -> int:
    if not value.lstrip("-").isdigit() or int(value) < 1:
        raise argparse.ArgumentTypeError("--top must be at least 1")
    return int(value)


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> "None":
        raise _Usage(message)


def _build() -> argparse.ArgumentParser:
    p = _Parser(prog="logsieve", description="Mine logs into templates and diff them.")
    p.add_argument("--version", action="version", version=f"logsieve {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True, parser_class=_Parser)
    common = _Parser(add_help=False)
    common.add_argument("--threshold", type=_threshold, default=0.6)
    common.add_argument("--keep-emails", action="store_true")
    common.add_argument("--format", choices=FORMATS, default="text")
    common.add_argument("--out", type=Path)
    common.add_argument("--out-dir", type=Path)
    common.add_argument("--formats", default="md,json,csv")
    m = sub.add_parser("mine", parents=[common], help="mine templates")
    m.add_argument("logs", nargs="+", type=Path)
    m.add_argument("--top", type=_top)
    m.add_argument("--min-count", type=int, default=1)
    d = sub.add_parser("diff", parents=[common], help="diff two logs")
    d.add_argument("a", type=Path)
    d.add_argument("b", type=Path)
    d.add_argument("--fail-on-new-error", action="store_true")
    k = sub.add_parser("mask", help="show token masks")
    k.add_argument("tokens", nargs="+")
    k.add_argument("--keep-emails", action="store_true")
    v = sub.add_parser("validate", help="check a log file")
    v.add_argument("log", type=Path)
    return p


def _emit(text: str, out: Path | None) -> None:
    if out is None:
        sys.stdout.write(text)
    else:
        out.write_text(text, encoding="utf-8", newline="\n")


def _load(paths: Sequence[Path], threshold: float, keep: bool) -> MineResult:
    for p in paths:
        if not p.is_file():
            raise FileNotFoundError(f"cannot read {p}")
    r = mine_files(list(paths), threshold, keep)
    if r.parsed == 0:
        raise ValueError(f"no parsable lines in {', '.join(p.name for p in paths)}")
    return r


def _write_all(out_dir: Path, name: str, formats: str, renders: dict[str, Callable[[], str]]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for fmt in (f.strip() for f in formats.split(",") if f.strip()):
        if fmt not in renders:
            raise _Usage(f"unsupported format: {fmt}")
        (out_dir / f"{name}.{EXT[fmt]}").write_text(renders[fmt](), encoding="utf-8", newline="\n")


def _run(args: argparse.Namespace) -> int:
    if args.cmd == "mask":
        for t in args.tokens:
            print(f"{t} -> {mask_token(t, args.keep_emails)}")
        return 0
    if args.cmd == "validate":
        try:
            r = _load([args.log], 0.6, False)
        except (OSError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        print(f"{r.parsed} parsed, {r.unparsed} unparsed")
        return 0
    if args.out and args.out_dir:
        raise _Usage("--out and --out-dir cannot be combined")
    if args.cmd == "mine":
        r = _load(args.logs, args.threshold, args.keep_emails)
        d = report.mine_data(r, args.top, args.min_count)
        renders = {"text": lambda: report.mine_text(d), "md": lambda: report.mine_md(d),
                   "json": lambda: report.mine_json(d), "csv": lambda: report.mine_csv(d)}
        name = "report"
    else:
        ra = _load([args.a], args.threshold, args.keep_emails)
        rb = _load([args.b], args.threshold, args.keep_emails)
        rows = diff_results(ra, rb)
        d = report.diff_data(rows)
        renders = {"text": lambda: report.diff_text(d), "md": lambda: report.diff_md(d),
                   "json": lambda: report.diff_json(d), "csv": lambda: report.diff_csv(d)}
        name = "diff"
    if args.out_dir:
        _write_all(args.out_dir, name, args.formats, renders)
    else:
        _emit(renders[args.format](), args.out)
    if args.cmd == "diff" and args.fail_on_new_error and d["new_errors"]:
        print("gate: new ERROR template found", file=sys.stderr)
        return 3
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return the exit code."""
    try:
        args = _build().parse_args(argv)
        return _run(args)
    except _Usage as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        return 2
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 0
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
