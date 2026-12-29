"""The sums: how much brothers and sisters share, once luck is taken out."""

from __future__ import annotations

import math
import random
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Optional

GROUPS = (("had not won", 0.0), ("won less than 1 race in 10", 0.1), ("won 1 in 10 to 1 in 5", 0.2), ("won more than 1 in 5", 1.01))


@dataclass(frozen=True)
class Horse:
    """One horse in one year of its life: the year, its mother, and how its races went."""

    year: int
    dam: str
    runs: int
    won: int
    placed: int
    """Runs in which it came first, second or third."""


def families(horses: Iterable[Horse]) -> dict[str, list[Horse]]:
    """The horses by their mother, eldest first."""
    out: dict[str, list[Horse]] = defaultdict(list)
    for h in sorted(horses, key=lambda h: (h.dam, h.year)):
        out[h.dam].append(h)
    return dict(out)


def _weight(runs: int) -> float:
    """What a horse counts for. More runs say more about it, but twenty do not say four times as much as five."""
    return runs / (runs + 10)


def _parts(rows: list[Any], luck: random.Random, parts: int = 200) -> list[tuple[float, ...]]:
    """The families dealt at random into some hundred parts, each added up. Drawing parts gives the same range as drawing families, much sooner."""
    order = rows[:]
    luck.shuffle(order)
    return [tuple(sum(r[k] for r in some) for k in range(len(rows[0]))) for n in range(parts) if (some := order[n::parts])]


def shared(horses: Iterable[Horse], got: Callable[[Horse], int], *, tries: int = 1000) -> dict[str, Optional[float]]:
    """How far horses really differ, and how much of that brothers and sisters share.

    Two horses have their luck apart from each other. So whatever a pair has in common, over thousands of pairs, is not luck. How far
    single horses differ is measured after taking off what luck alone would give over that many runs.
    """
    kin = families(horses)
    runs: dict[int, int] = defaultdict(int)
    hits: dict[int, int] = defaultdict(int)
    for list_ in kin.values():
        for h in list_:
            runs[h.year] += h.runs
            hits[h.year] += got(h)
    usual = {y: hits[y] / runs[y] for y in runs}
    # For each mare: what her pairs have in common, the weight of that, how far her horses differ beyond luck, and the weight of that.
    rows: list[tuple[float, float, float, float]] = []
    for list_ in kin.values():
        off = [(got(h) / h.runs - usual[h.year], _weight(h.runs), h) for h in list_]
        same = pairs = apart = weight = 0.0
        for n, (x, w, h) in enumerate(off):
            m = usual[h.year]
            apart += w * (x * x - m * (1 - m) / h.runs)
            weight += w * (1 - 1 / h.runs)
            for other, v, _ in off[n + 1:]:
                same += w * v * x * other
                pairs += w * v
        rows.append((same, pairs, apart, weight))

    def link(some: list[Any]) -> tuple[Optional[float], float]:
        a, b, c, d = (sum(r[k] for r in some) for k in range(4))
        real = c / d if d else 0.0
        return ((a / b) / real if b and real > 0 else None), max(0.0, real)

    value, real = link(rows)
    out: dict[str, Optional[float]] = {"differ": round(100 * math.sqrt(real), 1), "link": None if value is None else round(value, 3), "low": None, "high": None}
    if value is not None and sum(r[1] > 0 for r in rows) >= 50:
        # Whole families are drawn, since the pairs of one mare go together.
        luck = random.Random(1)
        parts = _parts(rows, luck)
        drawn = sorted(found for _ in range(tries) if (found := link(luck.choices(parts, k=len(parts)))[0]) is not None)
        out.update(low=round(drawn[int(len(drawn) * 0.025)], 3), high=round(drawn[int(len(drawn) * 0.975)], 3))
    return out


def groups(horses: Iterable[Horse], *, tries: int = 1000) -> list[dict[str, Any]]:
    """How horses fared, by the record their elder brothers and sisters had at the same age. Nothing here looks ahead."""
    found: dict[int, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
    for dam, list_ in families(horses).items():
        for n, h in enumerate(list_):
            before = [e for e in list_[:n] if e.year < h.year]
            if before:
                rate = sum(e.won for e in before) / sum(e.runs for e in before)
                g = 0 if rate == 0 else next(k for k, (_, top) in enumerate(GROUPS) if k and rate < top)
                for k, x in enumerate((1, h.runs, h.won)):
                    found[g][dam][k] += x
    out = []
    luck = random.Random(1)
    for g, (name, _) in enumerate(GROUPS):
        rows = list(found[g].values())
        n, runs, won = (sum(r[k] for r in rows) for k in range(3))
        row: dict[str, Any] = {"name": name, "horses": n, "runs": runs, "won": won, "won_pct": round(100 * won / runs, 1) if runs else None, "low": None, "high": None}
        if runs:
            parts = _parts(rows, luck)
            drawn = sorted(sum(r[2] for r in some) / sum(r[1] for r in some) for some in (luck.choices(parts, k=len(parts)) for _ in range(tries)))
            row.update(low=round(100 * drawn[int(tries * 0.025)], 1), high=round(100 * drawn[int(tries * 0.975)], 1))
        out.append(row)
    return out


def report(horses: Iterable[Horse]) -> dict[str, Any]:
    """Everything the tool prints."""
    every = [h for h in horses if h.runs > 0]
    kin = families(every)
    sizes = [len(x) for x in kin.values()]
    return {"from": min((h.year for h in every), default=None), "to": max((h.year for h in every), default=None), "horses": len(every), "runs": sum(h.runs for h in every), "families": sum(n > 1 for n in sizes),
            "pairs": sum(n * (n - 1) // 2 for n in sizes), "won_pct": round(100 * sum(h.won for h in every) / max(1, sum(h.runs for h in every)), 1),
            "winning": shared(every, lambda h: h.won), "placing": shared(every, lambda h: h.placed), "groups": groups(every)}


def verdict(r: dict[str, Any]) -> list[str]:
    """What the figures say, and no more."""
    x = r["winning"]
    if x["low"] is None:
        return ["Too few brothers and sisters to tell. Read more years, or ask for fewer runs with --least."]
    if x["low"] <= 0:
        return ["No clear sign of it: brothers and sisters are no more alike in how often they win than luck could make them."]
    out = [f"Yes, but only in part. Of all that sets one horse's winning apart from another's, brothers and sisters share {x['link']:.0%} (probably {x['low']:.0%} to {x['high']:.0%})."]
    first, last = r["groups"][0], r["groups"][-1]
    if first["runs"] and last["runs"]:
        if last["low"] > first["high"]:
            out.append(f"Horses whose elder brothers and sisters won more than 1 race in 5 won {last['won_pct']}% of theirs. Where the elder ones had not won, it was {first['won_pct']}%.")
        else:
            out.append(f"It hardly shows from horse to horse: {last['won_pct']}% of races won after the best elder brothers and sisters, and {first['won_pct']}% after those that had not won.")
    out.append("What they share is more than the mother: often the same owner and trainer too, and sometimes the same father.")
    return out
