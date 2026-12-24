"""Deterministic reports: text, Markdown, JSON, CSV."""

import csv
import io
import json

from log_sieve.diff import ORDER, DiffRow
from log_sieve.mine import LEVELS, MineResult

FOOTER = (
    "Logs can contain secrets and personal data. Reports show templates and at most one masked "
    "example per template, but masking is rule-based and incomplete: review outputs before "
    "sharing. The tool is a heuristic and can merge unrelated messages or split related ones."
)


def _share(count: int, total: int) -> float:
    return round(count / total, 4) if total else 0.0


def mine_data(r: MineResult, top: int | None = None, min_count: int = 1) -> dict[str, object]:
    """Build the JSON-serialisable report structure."""
    cl = [c for c in r.clusters if c.count >= min_count]
    if top:
        cl = cl[:top]
    peak = r.peak
    return {
        "inputs": r.inputs,
        "threshold": r.threshold,
        "parsed": r.parsed,
        "unparsed": r.unparsed,
        "templates_total": len(r.clusters),
        "warnings": r.warnings,
        "headline": r.headline(),
        "levels": r.levels,
        "peak_minute": {"minute": peak[0], "count": peak[1]} if peak else None,
        "templates": [
            {
                "rank": i, "id": c.id, "level": c.level, "count": c.count,
                "share": _share(c.count, r.parsed), "first_seen": c.first_seen.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "last_seen": c.last_seen.strftime("%Y-%m-%dT%H:%M:%SZ"), "template": c.template,
                "example": c.example,
            }
            for i, c in enumerate(cl, 1)
        ],
        "footer": FOOTER,
    }


def mine_json(d: dict[str, object]) -> str:
    """Render JSON with sorted keys."""
    return json.dumps(d, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def _rows(d: dict[str, object]) -> list[dict[str, object]]:
    rows = d["templates"]
    assert isinstance(rows, list)
    return rows


def mine_text(d: dict[str, object]) -> str:
    """Render the plain-text report."""
    lines = [str(d["headline"]), ""]
    for t in _rows(d):
        lines.append(f"{t['rank']:>3}  {t['level']:<5} {t['count']:>6}  {t['share']:.4f}  {t['template']}")
    return "\n".join(lines) + "\n"


def mine_md(d: dict[str, object]) -> str:
    """Render the Markdown report."""
    lv = d["levels"]
    assert isinstance(lv, dict)
    out = ["# log-sieve report", "", f"Inputs: {', '.join(map(str, d['inputs']))}  ",  # type: ignore[call-overload]
           f"Threshold: {d['threshold']}", "", str(d["headline"]), ""]
    for w in d["warnings"]:  # type: ignore[attr-defined]
        out.append(f"Warning: {w}")
    out += ["## Levels", "", "| Level | Lines |", "| --- | ---: |"]
    out += [f"| {k} | {lv[k]} |" for k in LEVELS]
    pk = d["peak_minute"]
    if isinstance(pk, dict):
        out += ["", f"Peak minute: {pk['minute']} with {pk['count']} lines.", ""]
    out += ["## Templates", "", "| Rank | Id | Level | Count | Share | First seen | Last seen | Template |",
            "| ---: | --- | --- | ---: | ---: | --- | --- | --- |"]
    for t in _rows(d):
        tpl = str(t["template"]).replace("|", "\\|")
        out.append(f"| {t['rank']} | {t['id']} | {t['level']} | {t['count']} | {t['share']:.4f} | "
                   f"{t['first_seen']} | {t['last_seen']} | `{tpl}` |")
    out += ["", "## Masked examples", ""]
    out += [f"- {t['id']}: `{t['example']}`" for t in _rows(d)]
    out += ["", "## Limitations", "",
            "Clustering is positional and order dependent; messages with different token counts are never merged.",
            "", "## Responsible use", "", FOOTER, ""]
    return "\n".join(out)


def mine_csv(d: dict[str, object]) -> str:
    """Render the template table as CSV."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["rank", "id", "level", "count", "share", "first_seen", "last_seen", "template"])
    for t in _rows(d):
        w.writerow([t["rank"], t["id"], t["level"], t["count"], f"{t['share']:.4f}",
                    t["first_seen"], t["last_seen"], t["template"]])
    return buf.getvalue()


def diff_data(rows: list[DiffRow]) -> dict[str, object]:
    """Build the JSON-serialisable diff structure."""
    return {
        "counts": {k: sum(1 for r in rows if r.category == k) for k in ORDER},
        "new_errors": sum(1 for r in rows if r.new_error),
        "rows": [
            {"category": r.category, "level": r.level, "template": r.template, "count_a": r.count_a,
             "count_b": r.count_b, "share_a": round(r.share_a, 4), "share_b": round(r.share_b, 4)}
            for r in rows
        ],
        "footer": FOOTER,
    }


def diff_json(d: dict[str, object]) -> str:
    """Render diff JSON."""
    return json.dumps(d, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def diff_text(d: dict[str, object]) -> str:
    """Render the plain-text diff."""
    counts = d["counts"]
    assert isinstance(counts, dict)
    lines = ["  ".join(f"{k} {counts[k]}" for k in ORDER), ""]
    for r in d["rows"]:  # type: ignore[attr-defined]
        lines.append(f"{r['category']:<6} {r['level']:<5} {r['count_a']:>5} -> {r['count_b']:<5} "
                     f"{r['share_a']:.4f} -> {r['share_b']:.4f}  {r['template']}")
    return "\n".join(lines) + "\n"


def diff_md(d: dict[str, object]) -> str:
    """Render the Markdown diff."""
    counts = d["counts"]
    assert isinstance(counts, dict)
    out = ["# log-sieve diff", "", ", ".join(f"{k} {counts[k]}" for k in ORDER), "",
           "| Category | Level | Count A | Count B | Share A | Share B | Template |",
           "| --- | --- | ---: | ---: | ---: | ---: | --- |"]
    for r in d["rows"]:  # type: ignore[attr-defined]
        tpl = str(r["template"]).replace("|", "\\|")
        out.append(f"| {r['category']} | {r['level']} | {r['count_a']} | {r['count_b']} | "
                   f"{r['share_a']:.4f} | {r['share_b']:.4f} | `{tpl}` |")
    out += ["", "## Responsible use", "", FOOTER, ""]
    return "\n".join(out)


def diff_csv(d: dict[str, object]) -> str:
    """Render the diff as CSV."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["category", "level", "count_a", "count_b", "share_a", "share_b", "template"])
    for r in d["rows"]:  # type: ignore[attr-defined]
        w.writerow([r["category"], r["level"], r["count_a"], r["count_b"],
                    f"{r['share_a']:.4f}", f"{r['share_b']:.4f}", r["template"]])
    return buf.getvalue()
