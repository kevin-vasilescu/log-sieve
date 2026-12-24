"""Streaming mining of log files."""

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from log_sieve.cluster import Cluster, Clusterer
from log_sieve.mask import mask_message
from log_sieve.parse import parse_line

LEVELS = ("DEBUG", "INFO", "WARN", "ERROR")


@dataclass
class MineResult:
    """Result of mining one or more files as a single stream."""

    inputs: list[str]
    threshold: float
    parsed: int
    unparsed: int
    clusters: list[Cluster]
    levels: dict[str, int]
    timeline: dict[str, int]
    overflow: int = 0
    truncated: int = 0
    warnings: list[str] = field(default_factory=list)

    @property
    def peak(self) -> tuple[str, int] | None:
        """Busiest minute; ties go to the earliest minute."""
        if not self.timeline:
            return None
        minute = min(self.timeline, key=lambda m: (-self.timeline[m], m))
        return minute, self.timeline[minute]

    def headline(self) -> str:
        """One-line summary."""
        base = f"{self.parsed} parsed lines, {self.unparsed} unparsed, {len(self.clusters)} templates."
        if self.clusters:
            top = self.clusters[0]
            base += f" Top: {top.template} ({top.count})."
        return base


def rank(clusters: list[Cluster]) -> list[Cluster]:
    """Sort by count desc, first_seen asc, template asc."""
    return sorted(clusters, key=lambda c: (-c.count, c.first_seen, c.template))


def mine_files(paths: list[Path], threshold: float = 0.6, keep_emails: bool = False) -> MineResult:
    """Mine files in order as one stream, reading line by line."""
    cl = Clusterer(threshold)
    parsed = unparsed = 0
    levels: Counter[str] = Counter()
    timeline: Counter[str] = Counter()
    for path in paths:
        with path.open("r", encoding="utf-8-sig", errors="replace", newline=None) as fh:
            for line in fh:
                rec = parse_line(line)
                if rec is None:
                    if line.strip():
                        unparsed += 1
                    continue
                ts, level, msg = rec
                tokens = mask_message(msg, keep_emails)
                if not tokens:
                    unparsed += 1
                    continue
                parsed += 1
                levels[level] += 1
                timeline[ts.strftime("%Y-%m-%dT%H:%MZ")] += 1
                cl.add(ts, level, tokens)
    warnings = []
    if cl.overflow:
        warnings.append(f"{cl.overflow} lines exceeded the 5000 template limit")
    if cl.truncated:
        warnings.append(f"{cl.truncated} messages truncated to 200 tokens")
    return MineResult(
        [p.name for p in paths], threshold, parsed, unparsed, rank(cl.clusters),
        {lv: levels.get(lv, 0) for lv in LEVELS}, dict(sorted(timeline.items())),
        cl.overflow, cl.truncated, warnings,
    )
