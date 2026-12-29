"""Horses by their mother from the Horse Racing API, year by year, and a file of your own to keep them in."""

from __future__ import annotations

import json
import os
from typing import Any, Callable, Iterable, Optional

from ..api import Api
from ..common import opened
from .kin import Horse



def horse_of(row: dict[str, Any], year: int) -> Optional[Horse]:
    """One horse, or None when more than one stands behind the row.

    A mare has one foal a year. So her runners of one age in one year are one horse, unless there were twins or two mares share a name.
    """
    n, dam = [row.get(k) for k in ("runs", "first", "second", "third")], row.get("dam")
    if row.get("horses") != 1 or not dam or any(type(x) is not int for x in n) or not n[0]:
        return None
    return Horse(year, str(dam), int(n[0] or 0), int(n[1] or 0), sum(int(x or 0) for x in n[1:]))


def read(api: Api, years: Iterable[int], region: str, kind: str, age: int, least: int, tell: Callable[[int, int], None]) -> list[Horse]:
    """Every horse of that age in these years, with its mother."""
    found: dict[tuple[int, str], Horse] = {}
    which = list(years)
    tell(0, len(which))
    for n, year in enumerate(which, 1):
        for row in api.groups("/analysis/angles", "dam", age_band=age, region=region, run_type=kind, date_from=f"{year}-01-01", date_to=f"{year}-12-31", min_runs=least, order="dim"):
            h = horse_of(row, year)
            if h:
                found[(h.year, h.dam)] = h
        tell(n, len(which))
    return list(found.values())


def keep(path: str, about: str, horses: list[Horse]) -> None:
    """What they are on the first line, then one horse a line."""
    with open(path + ".part", "w", encoding="utf-8") as f:
        f.write(json.dumps({"holds": "families", "about": about}, ensure_ascii=False) + "\n")
        for h in horses:
            f.write(json.dumps([h.year, h.dam, h.runs, h.won, h.placed], ensure_ascii=False) + "\n")
    os.replace(path + ".part", path)


def load(path: str) -> tuple[str, list[Horse]]:
    opened(path, "families")
    with open(path, encoding="utf-8") as f:
        about = str(json.loads(f.readline())["about"])
        return about, [Horse(*json.loads(line)) for line in f]
