"""Made-up runners whose real differences are known."""

from __future__ import annotations

import random
from collections import defaultdict
from typing import Any, Iterable

from horse_racing_analysis.sires.read import DISTANCES
from horse_racing_analysis.sires.stats import Row

GOINGS = ("Good To Firm", "Good", "Good (Good to Soft in places)", "Good To Soft", "Soft", "Heavy", "Standard")


def runs_of(sires_: int, years: Iterable[int], *, horses: int, sires: float, leaning: float, seed: int = 1) -> list[tuple[Any, ...]]:
    """One line a run: year, sire, horse, distance, going, age, place. ``sires`` is how far sires differ, and ``leaning`` how far they do for stayers."""
    luck = random.Random(seed)
    good = {f"Sire {n:03}": (luck.gauss(0, sires), luck.gauss(0, leaning)) for n in range(sires_)}
    out = []
    for year in years:
        for sire, (level, stays) in good.items():
            for h in range(luck.randint(horses // 2, horses * 3 // 2)):
                own = luck.gauss(0, 0.076)
                for _ in range(luck.randint(3, 9)):
                    distance = luck.choice(DISTANCES)
                    p = min(0.9, max(0.005, 0.12 + level + own + (stays if distance == "staying" else 0)))
                    x = luck.random()
                    out.append((year, sire, f"{year}-{sire}-{h}", distance, luck.choice(GOINGS), 3, 1 if x < p else 2 if x < 2 * p else 3 if x < 3 * p else 9))
    return out


def rows_of(runs: list[tuple[Any, ...]], halves: int = 0) -> list[Row]:
    """Year by year, or at each distance before and from the year ``halves``."""
    found: dict[tuple[int, str, str], list[tuple[Any, ...]]] = defaultdict(list)
    for r in runs:
        found[(1 if r[0] < halves else 2, r[3], r[1]) if halves else (r[0], "", r[1])].append(r)
    return [Row(p, v, s, len({r[2] for r in x}), len(x), sum(r[6] == 1 for r in x), sum(r[6] <= 3 for r in x)) for (p, v, s), x in found.items()]
