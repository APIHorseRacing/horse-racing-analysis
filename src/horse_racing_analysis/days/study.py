"""How a horse runs by the days since its last race, beside its own other runs. Plain sums, with no API.

A table of all runners by days off says little: horses that are brought back soon are not the same horses as those that rest
for months. So each run is set beside others of the same horse. Not beside its earlier ones, though. A good run brings a horse
back sooner, or later, and then the days off already say something about the runs before. So a run is set beside the horse's
**later** ones, which its days off could not know of, and how it ran last time is counted by itself.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Iterable, Optional, Sequence

BANDS: tuple[tuple[str, int, int], ...] = (("1 to 7 days", 0, 7), ("8 to 14", 8, 14), ("15 to 28", 15, 28), ("29 to 42", 29, 42), ("43 to 60", 43, 60), ("61 to 90", 61, 90), ("91 to 180", 91, 180), ("over 180", 181, 10**6))
USUAL = 2
"""The band that the others are set beside: most horses run again after 15 to 28 days."""
LONG = 90
"""After more days than this, the run after next is looked at too."""
STAGES = (4, 7, 13, 25)
"""A horse's own run number at which another part of its career begins. Young horses improve, and old ones fade."""
LEAST = 4
"""A horse with fewer runs than this says nothing about itself."""


@dataclass(frozen=True)
class Run:
    horse: str
    date: str
    days: Optional[int]
    """Days since its last race, or None on a first run."""
    beaten: float
    """The share of its rivals that it beat, from 0 to 1. A horse that did not finish beat none."""
    won: bool
    counts: bool = True
    """False for a race of another type. It is not looked at, but it was the last race before the next one."""


def band(days: int) -> int:
    return next(k for k, (_, low, high) in enumerate(BANDS) if low <= days <= high)


NAMES = [k for k in range(len(BANDS)) if k != USUAL]
SECOND, BEFORE = len(NAMES), len(NAMES) + 1
SIZE = BEFORE + 1 + len(STAGES)


def _facts(run: Run, last: Run, number: int) -> Optional[list[float]]:
    """What is known of a run before it is run: its days off, whether it is the second one back, the last result and the part of the career."""
    if run.days is None:
        return None
    x, k = [0.0] * SIZE, band(run.days)
    if k != USUAL:
        x[NAMES.index(k)] = 1.0
    x[SECOND] = float(last.days is not None and last.days > LONG and run.days <= LONG)
    x[BEFORE] = last.beaten
    stage = sum(number >= s for s in STAGES)
    if stage:
        x[BEFORE + stage] = 1.0
    return x


def _careers(runs: Iterable[Run]) -> list[list[Run]]:
    found: dict[str, dict[str, Run]] = defaultdict(dict)
    for r in runs:
        found[r.horse][r.date] = r
    return [[c[day] for day in sorted(c)] for c in found.values() if sum(r.counts for r in c.values()) >= LEAST]


def _inverse(a: list[list[float]]) -> Optional[list[list[float]]]:
    n = len(a)
    m = [row[:] + [float(i == j) for j in range(n)] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[p][c]) < 1e-9:
            return None
        m[c], m[p] = m[p], m[c]
        head = m[c][c]
        m[c] = [v / head for v in m[c]]
        for r in range(n):
            if r != c and m[r][c]:
                f = m[r][c]
                m[r] = [v - f * w for v, w in zip(m[r], m[c])]
    return [row[n:] for row in m]


def own(careers: Sequence[list[Run]]) -> Optional[tuple[list[float], list[list[float]]]]:
    """What each fact is worth, in the share of rivals beaten, and how sure that is.

    Each run stands beside the mean of the same horse's later runs. The equations are weighed by what was known before the run
    alone, so what a run does to the days off after it cannot come back into the answer.
    """
    groups: list[list[tuple[list[float], list[float], float]]] = []
    total, count = [0.0] * SIZE, 0
    for career in careers:
        later_x, later_y, later, rows = [0.0] * SIZE, 0.0, 0, []
        for t in range(len(career) - 1, 0, -1):
            x = _facts(career[t], career[t - 1], t + 1) if career[t].counts else None
            if x is None:
                continue
            y = career[t].beaten
            if later:
                w = math.sqrt(later / (later + 1))
                rows.append((x, [w * (a - b / later) for a, b in zip(x, later_x)], w * (y - later_y / later)))
                total = [a + b for a, b in zip(total, x)]
                count += 1
            later_x = [a + b for a, b in zip(later_x, x)]
            later_y, later = later_y + y, later + 1
        if rows:
            groups.append(rows)
    if len(groups) < 30:
        return None
    # A fact that nearly no run has cannot be weighed: it is taken out, and its worth stays unknown.
    held = [k for k in range(SIZE) if k == BEFORE or total[k] >= 20]
    mean = [t / count for t in total]
    a = [[0.0] * len(held) for _ in held]
    b = [0.0] * len(held)
    ready = []
    for rows in groups:
        g = [([x[k] - mean[k] for k in held], [d[k] for k in held], y) for x, d, y in rows]
        ready.append(g)
        for z, d, y in g:
            for i, zi in enumerate(z):
                b[i] += zi * y
                line = a[i]
                for j, dj in enumerate(d):
                    if dj:
                        line[j] += zi * dj
    turned = _inverse(a)
    if turned is None:
        return None
    worth = [sum(u * v for u, v in zip(row, b)) for row in turned]
    # The runs of one horse belong together, so the sureness comes from horses, not from runs.
    spread = [[0.0] * len(held) for _ in held]
    for g in ready:
        s = [0.0] * len(held)
        for z, d, y in g:
            miss = y - sum(u * v for u, v in zip(worth, d))
            s = [u + zi * miss for u, zi in zip(s, z)]
        moved = [sum(u * v for u, v in zip(row, s)) for row in turned]
        for i, ti in enumerate(moved):
            for j, tj in enumerate(moved):
                spread[i][j] += ti * tj
    full = [math.nan] * SIZE
    var = [[math.nan] * SIZE for _ in range(SIZE)]
    for i, k in enumerate(held):
        full[k] = worth[i]
        for j, m in enumerate(held):
            var[k][m] = spread[i][j]
    return full, var


def report(runs: Iterable[Run]) -> dict[str, Any]:
    """The plain table, and every band beside 15 to 28 days for the same horses, in points: rivals beaten of a hundred."""
    careers = _careers(runs)
    every = [r for c in careers for r in c if r.counts]
    table = []
    found = own(careers)
    # Seven bands and the second run back are looked at, so each has to be that much surer to count.
    sure = 2.73
    for k, (name, _, _) in enumerate(BANDS):
        rows = [r for r in every if r.days is not None and band(r.days) == k]
        line: dict[str, Any] = {"days": name, "runs": len(rows), "won_pct": round(100 * sum(r.won for r in rows) / len(rows), 1) if rows else None,
                                "beaten_pct": round(100 * sum(r.beaten for r in rows) / len(rows), 1) if rows else None, "own": None, "low": None, "high": None, "clear": False}
        if k == USUAL:
            line.update(own=0.0)
        elif found:
            line.update(_said(found, NAMES.index(k), sure))
        table.append(line)
    second = {"runs": sum(1 for c in careers for a, b in zip(c, c[1:]) if b.counts and a.days is not None and b.days is not None and a.days > LONG >= b.days), "own": None, "low": None, "high": None, "clear": False}
    if found:
        second.update(_said(found, SECOND, sure))
    return {"horses": len(careers), "runs": len(every), "from": min((r.date for r in every), default=None), "to": max((r.date for r in every), default=None), "table": table, "second_run_back": second}


def _said(found: tuple[list[float], list[list[float]]], k: int, sure: float) -> dict[str, Any]:
    worth, var = found
    if math.isnan(worth[k]):
        return {}
    se = math.sqrt(max(0.0, var[k][k]))
    return {"own": round(100 * worth[k], 1), "low": round(100 * (worth[k] - 1.96 * se), 1), "high": round(100 * (worth[k] + 1.96 * se), 1), "clear": abs(worth[k]) > sure * se}


def verdict(d: dict[str, Any]) -> list[str]:
    if all(r["low"] is None for r in d["table"]):
        return ["Too few horses to set each beside itself. It takes some hundreds."]
    out = []
    clear = [r for r in d["table"] if r["clear"]]
    for r in clear:
        out.append(f"After {r['days'] if 'days' in r['days'] else r['days'] + ' days'} a horse beats {abs(r['own'])} {'more' if r['own'] > 0 else 'fewer'} of a hundred rivals than the same horse after 15 to 28 (probably {_range(r)}).")
    if not clear:
        widest = max((max(abs(r["low"]), abs(r["high"])) for r in d["table"] if r["low"] is not None and r["runs"] >= 200), default=None)
        out.append("No number of days off stands out from 15 to 28 for the same horse." + (f" If there is a difference, it is likely under {math.ceil(widest)} rivals of a hundred." if widest is not None else ""))
    s = d["second_run_back"]
    if s["low"] is not None:
        out.append(f"The second run after a break of more than {LONG} days is " + (f"{'better' if s['own'] > 0 else 'worse'} than its days off alone would make it, by {abs(s['own'])} rivals of a hundred (probably {_range(s)})." if s["clear"] else f"not clearly better or worse than others (probably {_range(s)})."))
    return out


def _range(r: dict[str, Any]) -> str:
    return f"{r['low']:+} to {r['high']:+}"
