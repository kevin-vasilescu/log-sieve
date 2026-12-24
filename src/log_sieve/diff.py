"""Diff two mined logs."""

from dataclasses import dataclass

from log_sieve.mine import MineResult

ORDER = ("NEW", "SPIKE", "GONE", "DROP", "STABLE")
_EPS = 1e-9


@dataclass
class DiffRow:
    """One template compared across two logs."""

    category: str
    level: str
    template: str
    count_a: int
    count_b: int
    share_a: float
    share_b: float

    @property
    def new_error(self) -> bool:
        """True for NEW templates at level ERROR."""
        return self.category == "NEW" and self.level == "ERROR"


def diff_results(a: MineResult, b: MineResult) -> list[DiffRow]:
    """Classify every template of A and B."""
    ca = {(c.level, c.template): c.count for c in a.clusters}
    cb = {(c.level, c.template): c.count for c in b.clusters}
    rows: list[DiffRow] = []
    for key in ca.keys() | cb.keys():
        na, nb = ca.get(key, 0), cb.get(key, 0)
        sa = na / a.parsed if a.parsed else 0.0
        sb = nb / b.parsed if b.parsed else 0.0
        if na == 0:
            cat = "NEW"
        elif nb == 0:
            cat = "GONE"
        elif sb / sa >= 2.0 - _EPS and nb >= 3:
            cat = "SPIKE"
        elif sb / sa <= 0.5 + _EPS and na >= 3:
            cat = "DROP"
        else:
            cat = "STABLE"
        rows.append(DiffRow(cat, key[0], key[1], na, nb, sa, sb))
    rows.sort(key=lambda r: (ORDER.index(r.category), -max(r.count_a, r.count_b), r.template))
    return rows
