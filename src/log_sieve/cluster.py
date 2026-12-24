"""Deterministic, order-dependent template clustering."""

import hashlib
from dataclasses import dataclass, field
from datetime import datetime

WILDCARD = "<*>"
MAX_CLUSTERS = 5000
MAX_TOKENS = 200


@dataclass
class Cluster:
    """One message template with its statistics."""

    level: str
    tokens: list[str]
    count: int
    first_seen: datetime
    last_seen: datetime
    example: str
    minutes: dict[str, int] = field(default_factory=dict)

    @property
    def template(self) -> str:
        """Template string."""
        return " ".join(self.tokens)

    @property
    def id(self) -> str:
        """First 8 hex characters of SHA-256 of ``level|template``."""
        return hashlib.sha256(f"{self.level}|{self.template}".encode()).hexdigest()[:8]


def similarity(template: list[str], tokens: list[str]) -> float:
    """Fraction of positions where the template equals the line or is a wildcard."""
    hits = sum(1 for a, b in zip(template, tokens, strict=True) if a == b or a == WILDCARD)
    return hits / len(tokens)


class Clusterer:
    """Streaming clusterer keyed by (level, token count, first token)."""

    def __init__(self, threshold: float = 0.6) -> None:
        self.threshold = threshold
        self.clusters: list[Cluster] = []
        self.overflow = 0
        self.truncated = 0
        self._index: dict[tuple[str, int, str], list[Cluster]] = {}

    def add(self, ts: datetime, level: str, tokens: list[str]) -> None:
        """Add one masked line."""
        if len(tokens) > MAX_TOKENS:
            tokens = tokens[:MAX_TOKENS]
            self.truncated += 1
        key = (level, len(tokens), tokens[0])
        best: Cluster | None = None
        best_sim = -1.0
        for c in self._index.get(key, []):
            s = similarity(c.tokens, tokens)
            if s > best_sim:
                best, best_sim = c, s
        if best is not None and best_sim >= self.threshold - 1e-9:
            best.tokens = [a if a == b else WILDCARD for a, b in zip(best.tokens, tokens, strict=True)]
        elif len(self.clusters) >= MAX_CLUSTERS:
            self.overflow += 1
            return
        else:
            best = Cluster(level, list(tokens), 0, ts, ts, " ".join(tokens))
            self.clusters.append(best)
            self._index.setdefault(key, []).append(best)
        best.count += 1
        best.first_seen = min(best.first_seen, ts)
        best.last_seen = max(best.last_seen, ts)
        minute = ts.strftime("%Y-%m-%dT%H:%MZ")
        best.minutes[minute] = best.minutes.get(minute, 0) + 1
