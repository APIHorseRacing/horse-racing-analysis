"""The sums: how far sires really differ, once luck is taken out, and what that makes of each of them."""

from __future__ import annotations

import math
import random
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Iterable

FIFTHS = ("best fifth", "second fifth", "middle fifth", "fourth fifth", "last fifth")


@dataclass(frozen=True)
class Row:
    """The runners of one sire in one period, at one distance or on one going, or everywhere when ``value`` is empty."""

    period: int
    value: str
    sire: str
    horses: int
    runs: int
    won: int
    placed: int
    """Runs that ended in the first three."""


@dataclass(frozen=True)
class Kind:
    """What is counted, and how alike the runs of one horse are in it: 0 is not at all, and 1 is always the same."""

    name: str
    got: Callable[[Row], int]
    alike: float


# From 22,643 three-year-olds: single horses really differ by 7.6 points in a hundred in winning, and by 16.2 in coming in the first three.
WINNING = Kind("won", lambda r: r.won, 0.064)
PLACING = Kind("first three", lambda r: r.placed, 0.119)


def worth(horses: float, runs: float, kind: Kind) -> float:
    """How many runs of different horses these are worth. Fifty runs of five horses say less about a sire than fifty of fifty."""
    each = max(1.0, runs / max(1.0, horses))
    return runs / (1 + (each - 1) * kind.alike)


def usual(rows: Iterable[Row], kind: Kind) -> dict[tuple[int, str], float]:
    """The average of each period, at each value."""
    runs: dict[tuple[int, str], int] = defaultdict(int)
    hits: dict[tuple[int, str], int] = defaultdict(int)
    for r in rows:
        runs[r.period, r.value] += r.runs
        hits[r.period, r.value] += kind.got(r)
    return {k: hits[k] / n for k, n in runs.items() if n}


Units = dict[str, list[tuple[float, float]]]
"""For each sire one pair a period: how far its runners were from the average, and what that is worth in runs."""


def levels(rows: Iterable[Row], kind: Kind) -> Units:
    rows = list(rows)
    avg = usual(rows, kind)
    out: Units = defaultdict(list)
    for r in sorted(rows, key=lambda r: (r.sire, r.period)):
        if r.runs:
            out[r.sire].append((kind.got(r) / r.runs - avg[r.period, r.value], worth(r.horses, r.runs, kind)))
    return dict(out)


def leanings(rows: Iterable[Row], value: str, kind: Kind) -> Units:
    """How much better a sire's runners did at this value than at all the others, next to what is usual. How good they are drops out."""
    rows = list(rows)
    avg = usual(rows, kind)
    here: dict[tuple[str, int], tuple[float, float]] = {}
    rest: dict[tuple[str, int], list[Row]] = defaultdict(list)
    for r in rows:
        if r.runs and r.value == value:
            here[r.sire, r.period] = (kind.got(r) / r.runs - avg[r.period, value], worth(r.horses, r.runs, kind))
        elif r.runs:
            rest[r.sire, r.period].append(r)
    out: Units = defaultdict(list)
    for k in sorted(here):
        if k in rest:
            x, n = here[k]
            runs = sum(r.runs for r in rest[k])
            off = sum(kind.got(r) - r.runs * avg[r.period, r.value] for r in rest[k]) / runs
            m = sum(worth(r.horses, r.runs, kind) for r in rest[k])
            out[k[0]].append((x - off, 1 / (1 / n + 1 / m)))
    return dict(out)


def _points(variance: float) -> float:
    return round(100 * math.sqrt(max(0.0, variance)), 1)


def _percent(share: float) -> float:
    return round(100 * min(1.0, max(0.0, share)), 1)


def spread(units: Units, *, tries: int = 1000) -> dict[str, Any]:
    """How far sires really differ, in points in a hundred.

    The runners of one age in one year and in the next are different horses. So whatever two periods of a sire have in common, over
    hundreds of sires, is neither luck nor a single good horse: it is the sire, and the mares and owners that come with him.
    """
    rows = []
    for list_ in units.values():
        same = pairs = 0.0
        for n, (x, a) in enumerate(list_):
            for y, b in list_[n + 1:]:
                w = a * b / ((a + 200) * (b + 200))
                same += w * x * y
                pairs += w
        if pairs:
            rows.append((same, pairs))
    if not rows:
        return {"sires": 0, "variance": 0.0, "differ": None, "low": None, "high": None}
    variance = sum(a for a, _ in rows) / sum(b for _, b in rows)
    out: dict[str, Any] = {"sires": len(rows), "variance": max(0.0, variance), "differ": _points(variance), "low": None, "high": None}
    if len(rows) >= 30:
        luck = random.Random(1)
        drawn = []
        for _ in range(tries):
            some = luck.choices(rows, k=len(rows))
            drawn.append(sum(a for a, _ in some) / sum(b for _, b in some))
        drawn.sort()
        out.update(low=_points(drawn[int(tries * 0.025)]), high=_points(drawn[int(tries * 0.975)]))
    return out


def likely(units: Units, variance: float, base: float) -> dict[str, tuple[float, float, float]]:
    """For each sire how far from the average it really is likely to be, and the range. Few runs pull it to the average."""
    out = {}
    for sire, list_ in units.items():
        n = sum(w for _, w in list_)
        x = sum(v * w for v, w in list_) / n
        noise = base * (1 - base) / n
        keep = variance / (variance + noise) if variance > 0 else 0.0
        reach = 1.96 * math.sqrt(keep * noise)
        out[sire] = (keep * x, keep * x - reach, keep * x + reach)
    return out


def table(rows: Iterable[Row], variance: float, kind: Kind) -> list[dict[str, Any]]:
    """Every sire, the likely best first."""
    rows = [r for r in rows if r.runs]
    if not rows:
        return []
    base = sum(kind.got(r) for r in rows) / sum(r.runs for r in rows)
    sums: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for r in rows:
        for k, v in enumerate((r.horses, r.runs, kind.got(r))):
            sums[r.sire][k] += v
    out = [{"sire": s, "horses": sums[s][0], "runs": sums[s][1], "got": sums[s][2], "pct": _percent(sums[s][2] / sums[s][1]), "likely": _percent(base + x), "low": _percent(base + a), "high": _percent(base + b)}
           for s, (x, a, b) in likely(levels(rows, kind), variance, base).items()]
    return sorted(out, key=lambda r: (-r["likely"], r["sire"]))


def next_year(rows: Iterable[Row], kind: Kind, *, least: float = 50, tries: int = 1000) -> list[dict[str, Any]]:
    """Sires put in five groups by the years before, and how their next lot of horses then did. Nothing here looks ahead."""
    rows = [r for r in rows if r.runs]
    units: dict[int, dict[str, tuple[float, float]]] = defaultdict(dict)
    avg = usual(rows, kind)
    by_year: dict[int, dict[str, Row]] = defaultdict(dict)
    for r in rows:
        by_year[r.period][r.sire] = r
        units[r.period][r.sire] = (kind.got(r) / r.runs - avg[r.period, r.value], worth(r.horses, r.runs, kind))
    found: list[dict[str, list[int]]] = [defaultdict(lambda: [0, 0, 0]) for _ in FIFTHS]
    for year in sorted(by_year)[1:]:
        rank = []
        for sire in by_year[year]:
            before = [units[y][sire] for y in units if y < year and sire in units[y]]
            n = sum(w for _, w in before)
            if n >= least:
                rank.append((sum(x * w for x, w in before) / (n + 200), sire))
        rank.sort(reverse=True)
        for k, (_, sire) in enumerate(rank):
            r = by_year[year][sire]
            for i, v in enumerate((r.horses, r.runs, kind.got(r))):
                found[k * len(FIFTHS) // len(rank)][sire][i] += v
    out = []
    luck = random.Random(1)
    for name, group in zip(FIFTHS, found):
        got = list(group.values())
        runs = sum(g[1] for g in got)
        row: dict[str, Any] = {"name": name, "sires": len(got), "horses": sum(g[0] for g in got), "runs": runs, "pct": None, "low": None, "high": None}
        if runs:
            drawn = sorted(sum(g[2] for g in some) / sum(g[1] for g in some) for some in (luck.choices(got, k=len(got)) for _ in range(tries)))
            row.update(pct=round(100 * sum(g[2] for g in got) / runs, 1), low=round(100 * drawn[int(tries * 0.025)], 1), high=round(100 * drawn[int(tries * 0.975)], 1))
        out.append(row)
    return out


def suits(rows: Iterable[Row], values: Iterable[str], kind: Kind) -> list[dict[str, Any]]:
    """For each distance or going: whether sires differ in it beyond how good their runners are, and whose runners it suits most."""
    rows = [r for r in rows if r.runs]
    out = []
    for value in values:
        mine = [r for r in rows if r.value == value]
        runs = sum(r.runs for r in mine)
        if not runs:
            continue
        base = sum(kind.got(r) for r in mine) / runs
        units = leanings(rows, value, kind)
        real = spread(units)
        # A sire's name is only put to it when he has a hundred runs there.
        many = {s: sum(r.runs for r in mine if r.sire == s) for s in units}
        found: list[dict[str, Any]] = [{"sire": s, "runs": many[s], "extra": round(100 * x, 1), "low": round(100 * a, 1), "high": round(100 * b, 1)}
                 for s, (x, a, b) in likely(units, real["variance"], base).items() if many[s] >= 100]
        found.sort(key=lambda r: (-r["extra"], r["sire"]))
        out.append({"value": value, "runs": runs, "pct": round(100 * base, 1), **real, "sires_named": found})
    return out


def report(years: Iterable[Row], cuts: Iterable[Row], values: Iterable[str], kind: Kind) -> dict[str, Any]:
    """Everything the tool prints."""
    rows = [r for r in years if r.runs]
    runs = sum(r.runs for r in rows)
    real = spread(levels(rows, kind))
    return {"from": min(r.period for r in rows), "to": max(r.period for r in rows), "counted": kind.name, "sires": len({r.sire for r in rows}), "horses": sum(r.horses for r in rows), "runs": runs,
            "pct": round(100 * sum(kind.got(r) for r in rows) / runs, 1), "real": real, "table": table(rows, real["variance"], kind), "next_year": next_year(rows, kind), "suits": suits(cuts, values, kind)}


def interval(hits: int, runs: int, horses: int, kind: Kind) -> tuple[float, float]:
    """The range for one sire's own share, for runs that are not all of different horses."""
    n, p = worth(horses, runs, kind), hits / runs
    z = 1.96
    mid, reach = (p + z * z / (2 * n)) / (1 + z * z / n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return round(100 * max(0.0, mid - reach), 1), round(100 * min(1.0, mid + reach), 1)


def verdict(r: dict[str, Any]) -> list[str]:
    """What the figures say, and no more."""
    x: dict[str, Any] = r["real"]
    did = "won" if r["counted"] == "won" else "came in the first three in"
    if x["low"] is None:
        return ["Too few sires with runners in two years or more to tell. Read more years."]
    if x["low"] <= 0:
        return ["No clear sign that sires differ here: what is left could be luck."]
    out = [f"The sire tells. Runners by different sires really differ by about {x['differ']} points in a hundred, around an average of {r['pct']}%."]
    first, last = r["next_year"][0], r["next_year"][-1]
    if first["pct"] is not None and last["pct"] is not None:
        if first["low"] > last["high"]:
            out.append(f"It holds for the next lot of horses: those by the best fifth of sires so far {did} {first['pct']}% of their runs, and those by the last fifth {last['pct']}%.")
        else:
            out.append(f"It is not clear in the next lot of horses: {first['pct']}% for the best fifth of sires so far, and {last['pct']}% for the last fifth, and luck alone could do that.")
    if r["suits"]:
        yes = [str(s["value"]) for s in r["suits"] if s["low"]]
        no = [str(s["value"]) for s in r["suits"] if not s["low"]]
        if yes:
            out.append("Beyond how good they are, some sires' runners do take to it more than others': " + ", ".join(yes) + ".")
        if no:
            out.append("No clear sign of that for: " + ", ".join(no) + ".")
    return out
