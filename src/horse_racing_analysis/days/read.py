"""Horses and their runs from the Horse Racing API, and a file of your own to keep them in."""

from __future__ import annotations

import json
import os
import urllib.parse
from datetime import date, timedelta
from typing import Any, Callable, Iterator, Optional

from ..api import Api
from ..common import opened
from ..ratings import read as races
from .study import Run

SMALLEST = 3
"""With one rival, all or none are beaten."""
NOT_RUN = ("nonrun", "withdr", "scratch", "void", "reserve", "abandon")


def _share(row: dict[str, Any]) -> Optional[float]:
    """The share of its rivals that a horse beat, or None when it did not run or the result is not known."""
    place, field, why = row.get("position"), row.get("runners"), str(row.get("casualty") or "").replace("-", "").replace(" ", "").lower()
    if type(field) is not int or field < SMALLEST or any(w in why for w in NOT_RUN):
        return None
    if type(place) is int and 1 <= place <= field:
        return round((field - place) / (field - 1), 4)
    return 0.0 if place is None and why else None


def runs_of(horse: str, rows: list[dict[str, Any]], kind: str) -> list[Run]:
    """A horse's runs, oldest first. Races of another type stay in, marked, since they come between."""
    types = {r.get("run_type") for r in rows} - {None}
    out: list[Run] = []
    for row in sorted((r for r in rows if r.get("date")), key=lambda r: str(r["date"])):
        share, day = _share(row), str(row["date"])[:10]
        if share is None:
            continue
        days = row.get("last_run_days")
        if type(days) is not int or days < 0:
            days = (date.fromisoformat(day) - date.fromisoformat(out[-1].date)).days if out else None
        # Where the type of a race is not given, it is the wanted one only for a horse that never ran in another.
        out.append(Run(horse, day, days, share, row.get("position") == 1, row.get("run_type") == kind or (row.get("run_type") is None and types <= {kind})))
    return out


def _some(api: Api, region: str, kind: str, first: date, last: date, days: int) -> Iterator[str]:
    """Horses from one race on each of so many days, spread evenly over the time."""
    seen: set[str] = set()
    whole = (last - first).days + 1
    # In strides, so that stopping early still leaves days from the whole of it.
    stride = next(s for s in (7, 11, 13, 17, 19, 23, 29) if days % s)
    for n in range(days):
        day = first + timedelta(days=n * stride % days * whole // days)
        # No racing of that type on a day: the days after it are tried.
        for ahead in range(7):
            on = (day + timedelta(days=ahead)).isoformat()
            races = [r for r in api.rows("/races/search", region=region, run_type=kind, date_from=on, date_to=on) if r.get("race_id") and r.get("result_available") is not False]
            if races:
                break
        else:
            continue
        found = api.get(f"/races/{_q(races[n * 7 % len(races)]['race_id'])}/runners")["data"]
        for r in (found.get("runners") if isinstance(found, dict) else found) or []:
            if isinstance(r, dict) and r.get("horse_id") and r["horse_id"] not in seen:
                seen.add(r["horse_id"])
                yield str(r["horse_id"])


def read(api: Api, region: str, kind: str, first: date, last: date, horses: int, tell: Callable[[int, int], None]) -> list[Run]:
    """Every run between two days of so many horses."""
    out: list[Run] = []
    tell(0, horses)
    # Some eight new horses come from a race. More days are held ready than are needed.
    for n, horse in enumerate(_some(api, region, kind, first, last, max(2, horses // 3)), 1):
        window: dict[str, Any] = {"from": first.isoformat(), "to": last.isoformat()}
        out += runs_of(horse, list(api.rows(f"/horses/{_q(horse)}/form", **window)), kind)
        tell(n, horses)
        if n == horses:
            break
    return out


def keep(path: str, about: str, runs: list[Run]) -> None:
    """What they are on the first line, then one run a line."""
    with open(path + ".part", "w", encoding="utf-8") as f:
        f.write(json.dumps({"holds": "runs", "about": about}) + "\n")
        f.writelines(json.dumps([r.horse, r.date, r.days, r.beaten, r.won, r.counts]) + "\n" for r in runs)
    os.replace(path + ".part", path)


def load(path: str) -> tuple[str, list[Run]]:
    opened(path, "runs")
    with open(path, encoding="utf-8") as f:
        about = str(json.loads(f.readline())["about"])
        return about, [Run(*json.loads(line)) for line in f]


def from_races(path: str) -> tuple[str, list[Run]]:
    """Every run in the races that the ratings command keeps. The days are counted between the races in that file."""
    held = races.load(path)
    out: list[Run] = []
    ran: dict[str, str] = {}
    for race in sorted(held.races.values(), key=lambda r: (r.date, r.id)):
        field = len(race.places)
        for horse, place in race.places.items():
            before, ran[horse] = ran.get(horse), race.date
            if field < SMALLEST:
                continue
            days = (date.fromisoformat(race.date) - date.fromisoformat(before)).days if before else None
            # Places can go past the number that ran when a horse was disqualified.
            share = 0.0 if place is None else max(0.0, (field - place) / (field - 1))
            out.append(Run(horse, race.date, days, round(share, 4), place == 1))
    return f"{held.about['type']}, {held.about['region']}", out


def _q(text: Any) -> str:
    return urllib.parse.quote(str(text), safe="")
