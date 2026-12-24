"""Recompute the worked examples without importing log_sieve."""

import re
import sys
from datetime import datetime, timezone

MASKS = {
    "550e8400-e29b-41d4-a716-446655440000": "<UUID>", "10.0.0.1": "<IP>", "999.1.1.1": "999.1.1.1",
    "0x1F": "<HEX>", "42": "<NUM>", "-3.5": "<NUM>", "3.5.1": "3.5.1", "v2": "v2", "id=42": "id=<NUM>",
    "id=abc": "id=abc", "a=b=5": "a=b=5", "=5": "=5", "(42),": "(<NUM>),", "[10.0.0.1]": "[<IP>]",
    "ip=10.0.0.1": "ip=<IP>", "bob@example.com": "<EMAIL>", "/dev/sda1": "/dev/sda1",
    "key=abc123": "key=abc123",
}


def val(v):
    if re.fullmatch(r"[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", v):
        return "<UUID>"
    p = v.split(".")
    if len(p) == 4 and all(x.isdigit() and int(x) <= 255 for x in p):
        return "<IP>"
    if re.fullmatch(r"0[xX][0-9a-fA-F]+", v):
        return "<HEX>"
    if re.fullmatch(r"-?[0-9]+(\.[0-9]+)?", v):
        return "<NUM>"
    if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
        return "<EMAIL>"
    return v


def mask(tok):
    pre = len(tok) - len(tok.lstrip("(["))
    rest = tok[pre:]
    suf = len(rest) - len(rest.rstrip("),;:]"))
    core = rest[: len(rest) - suf] if suf else rest
    head, tail = tok[:pre], rest[len(core):]
    if "=" in core and not core.startswith("="):
        k, v = core.split("=", 1)
        core = k + "=" + val(v)
    else:
        core = val(core)
    return head + core + tail


def mine(lines, thr=0.6):
    cl = []
    parsed = bad = 0
    for ln in lines:
        m = re.match(r"^(\S+) (DEBUG|INFO|WARN|ERROR) (.+)$", ln.strip("\n"))
        if not m:
            bad += 1
            continue
        parsed += 1
        toks = [mask(t) for t in m.group(3).split()]
        best, bs = None, -1.0
        for c in cl:
            if c["lvl"] == m.group(2) and len(c["t"]) == len(toks) and c["t"][0] == toks[0] or (
                c["lvl"] == m.group(2) and len(c["t"]) == len(toks) and c["t"][0] == "<*>" and toks[0] == c["f"]
            ):
                s = sum(1 for a, b in zip(c["t"], toks) if a == b or a == "<*>") / len(toks)
                if s > bs:
                    best, bs = c, s
        ts = datetime.fromisoformat(m.group(1)).astimezone(timezone.utc)
        if best and bs >= thr - 1e-9:
            best["t"] = [a if a == b else "<*>" for a, b in zip(best["t"], toks)]
            best["n"] += 1
            best["last"] = ts
        else:
            cl.append({"lvl": m.group(2), "t": toks, "f": toks[0], "n": 1, "first": ts, "last": ts})
    return parsed, bad, cl


def main():
    errors = []
    for k, v in MASKS.items():
        if mask(k) != v:
            errors.append(f"mask {k}: {mask(k)} != {v}")
    base = "tests/fixtures/small/"
    a = open(base + "a.log", encoding="utf-8").readlines()
    b = open(base + "b.log", encoding="utf-8").readlines()
    pa, ua, ca = mine(a)
    pb, ub, cb = mine(b)
    ra = sorted(ca, key=lambda c: (-c["n"], c["first"], " ".join(c["t"])))
    got = [(c["lvl"], " ".join(c["t"]), c["n"]) for c in ra]
    want = [("INFO", "user <NUM> logged in from <IP>", 3), ("ERROR", "db timeout after <NUM> s on shard <NUM>", 3),
            ("WARN", "cache miss <*> region <*>", 2), ("INFO", "user <NUM> logged out", 1)]
    if (pa, ua) != (9, 1) or got != want:
        errors.append(f"example 2: {pa} {ua} {got}")
    if len(mine(a, 0.61)[2]) != 5:
        errors.append("threshold 0.61 should give 5 templates")
    da = {(c["lvl"], " ".join(c["t"])): c["n"] for c in ca}
    db = {(c["lvl"], " ".join(c["t"])): c["n"] for c in cb}
    cats = {}
    for key in da.keys() | db.keys():
        na, nb = da.get(key, 0), db.get(key, 0)
        if not na:
            c = "NEW"
        elif not nb:
            c = "GONE"
        elif (nb / pb) / (na / pa) >= 2 - 1e-9 and nb >= 3:
            c = "SPIKE"
        elif (nb / pb) / (na / pa) <= 0.5 + 1e-9 and na >= 3:
            c = "DROP"
        else:
            c = "STABLE"
        cats[c] = cats.get(c, 0) + 1
    if cats != {"NEW": 1, "SPIKE": 1, "GONE": 2, "DROP": 1}:
        errors.append(f"example 3: {cats}")
    for e in errors:
        print("MISMATCH", e)
    print("independent check:", "FAILED" if errors else "all examples match")
    return 1 if errors else 0


sys.exit(main())
