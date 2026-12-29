"""Runners by sire from the Horse Racing API, and a file of your own to keep them in."""

from __future__ import annotations

import json
import os
from collections import defaultdict
from typing import Any, Callable, Iterable, Optional

from ..api import Api
from ..common import opened
from .stats import Row

DISTANCES = ("sprint", "mile", "middle", "staying")
GROUNDS = ("firm or good to firm", "good", "good to soft", "soft or heavy", "all-weather or dirt")
VALUES = {"distance": DISTANCES, "going": GROUNDS}
PATH = "/analysis/angles"


def ground(going: Any) -> Optional[str]:
    """One of five kinds of ground. "Good (Good to Soft in places)" goes by its first part."""
    g = str(going or "").split("(")[0].split(",")[0].strip().lower()
    if not g:
        return None
    if g.startswith(("standard", "fast", "slow", "muddy", "sloppy", "wet fast")):
        return GROUNDS[4]
    if g in ("firm", "hard", "good to firm", "good/firm"):
        return GROUNDS[0]
    if g == "good":
        return GROUNDS[1]
    if g in ("good to soft", "good/soft", "good to yielding", "yielding"):
        return GROUNDS[2]
    if g.startswith(("soft", "heavy", "very soft", "yielding to soft")):
        return GROUNDS[3]
    return None


def row_of(row: dict[str, Any], period: int, value: str) -> Optional[Row]:
    """One sire's runners, or None when the sire is not known or a figure is missing."""
    n, sire = [row.get(k) for k in ("runs", "first", "second", "third")], row.get("sire")
    if not sire or any(type(x) is not int for x in n) or not n[0]:
        return None
    runs, first, second, third = (int(x or 0) for x in n)
    horses = row.get("horses")
    # Where the number of horses is not given, a horse is taken to have run five times.
    return Row(period, value, str(sire), horses if type(horses) is int and horses > 0 else max(1, runs // 5), runs, first, first + second + third)


def merge(rows: Iterable[Row]) -> list[Row]:
    """Rows of the same sire, period and value as one: soft and heavy are asked for apart."""
    sums: dict[tuple[int, str, str], list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    for r in rows:
        for k, v in enumerate((r.horses, r.runs, r.won, r.placed)):
            sums[r.period, r.value, r.sire][k] += v
    return [Row(p, v, s, *n) for (p, v, s), n in sums.items()]


def read(api: Api, first: int, last: int, cut: Optional[str], tell: Callable[[int, int], None], **filters: Any) -> tuple[list[Row], list[Row]]:
    """Every sire year by year, and, with ``cut``, at each distance or on each going in the first and the second half of the years."""
    half = (first + last) // 2
    halves = ((1, first, half), (2, half + 1, last))
    asks: list[tuple[int, str, str, str, dict[str, Any], int]] = [(y, "", f"{y}-01-01", f"{y}-12-31", {}, 5) for y in range(first, last + 1)]
    if cut == "distance":
        asks += [(p, v, f"{a}-01-01", f"{b}-12-31", {"distance_band": v}, 3) for p, a, b in halves for v in DISTANCES]
    elif cut == "going":
        for r in api.groups("/analysis/breakdown", "going", region=filters.get("region"), run_type=filters.get("run_type"), date_from=f"{first}-01-01", date_to=f"{last}-12-31", min_runs=1000):
            kind = ground(r.get("going"))
            if kind:
                asks += [(p, kind, f"{a}-01-01", f"{b}-12-31", {"going": r["going"]}, 3) for p, a, b in halves]
    years: list[Row] = []
    cuts: list[Row] = []
    tell(0, len(asks))
    for n, (period, value, a, b, more, least) in enumerate(asks, 1):
        for row in api.groups(PATH, "sire", date_from=a, date_to=b, min_runs=least, order="dim", **filters, **more):
            r_ = row_of(row, period, value)
            if r_:
                (cuts if value else years).append(r_)
        tell(n, len(asks))
    return merge(years), merge(cuts)


def one(api: Api, sire: str, first: int, last: int, tell: Callable[[int, int], None], **filters: Any) -> tuple[str, dict[str, list[dict[str, Any]]]]:
    """One sire split by year, age, distance and going, beside all runners in the same races."""
    splits = (("year", "year"), ("age", "age_band"), ("distance", "distance_band"), ("going", "going"))
    window = {"date_from": f"{first}-01-01", "date_to": f"{last}-12-31", **filters}
    out: dict[str, list[dict[str, Any]]] = {}
    tell(0, len(splits))
    for n, (name, by) in enumerate(splits, 1):
        sums: list[dict[str, list[int]]] = []
        for who in ({"sire": sire}, {}):
            found: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0])
            for row in api.groups(PATH, by, **window, **who):
                value = ground(row.get(by)) if by == "going" else row.get(by)
                r = row_of({**row, "sire": sire}, 0, "")
                if value is not None and r:
                    for k, v in enumerate((r.horses, r.runs, r.won, r.placed)):
                        found[str(value)][k] += v
            sums.append(found)
            if not found:
                break
        order = {v: k for k, v in enumerate(VALUES.get(name, ()))}
        his = sums[0]
        out[name] = [{"value": v, "horses": his[v][0], "runs": his[v][1], "won": his[v][2], "placed": his[v][3], "all": sums[1].get(v)} for v in sorted(his, key=lambda v: (order.get(v, 99), v))]
        tell(n, len(splits))
        if not his and n == 1:
            break
    return sire, out


def keep(path: str, about: str, years: list[Row], cuts: list[Row], cut: Optional[str]) -> None:
    """What they are on the first line, then one sire a line."""
    with open(path + ".part", "w", encoding="utf-8") as f:
        f.write(json.dumps({"holds": "sires", "about": about, "cut": cut}, ensure_ascii=False) + "\n")
        for r in years + cuts:
            f.write(json.dumps([r.period, r.value, r.sire, r.horses, r.runs, r.won, r.placed], ensure_ascii=False) + "\n")
    os.replace(path + ".part", path)


def load(path: str) -> tuple[str, list[Row], list[Row], Optional[str]]:
    opened(path, "sires")
    with open(path, encoding="utf-8") as f:
        head = json.loads(f.readline())
        rows = [Row(*json.loads(line)) for line in f]
    return str(head["about"]), [r for r in rows if not r.value], [r for r in rows if r.value], head["cut"]
