"""Finished races from the Horse Racing API, and a file of your own that grows race by race."""

from __future__ import annotations

import json
import os
import unicodedata
import urllib.parse
from calendar import monthrange
from dataclasses import dataclass, field
from typing import Any, Callable, Iterator, Optional, Sequence

from ..api import Api
from ..common import Stop, TYPES, opened
from .rate import Race

NOT_RUN = ("nonrun", "withdr", "scratch", "void", "reserve", "abandon")


class NotFound(Stop):
    """No such course or horse, or more than one."""


@dataclass
class Held:
    """The races of one choice, with the names of their horses."""

    about: dict[str, Any]
    races: dict[str, Race] = field(default_factory=dict)
    names: dict[str, str] = field(default_factory=dict)
    done: bool = False

    def take(self, row: list[Any]) -> None:
        self.races[row[0]] = Race(row[0], row[1], row[2], {h: place for h, _, place in row[3]})
        self.names.update({h: name for h, name, _ in row[3]})


def plain(name: str) -> str:
    """A name without accents, capitals, spaces and signs."""
    return "".join(c for c in unicodedata.normalize("NFKD", name) if c.isalnum()).casefold()


def ran(result: dict[str, Any]) -> list[list[Any]]:
    """Each horse that ran, as id, name and place. The place is None for a horse that fell or was pulled up."""
    out: dict[str, list[Any]] = {}
    for row in [*(result.get("result") or []), *(result.get("unplaced") or [])]:
        place = row.get("position")
        why = "".join(c for c in f"{row.get('casualty') or ''}{row.get('run_status') or ''}".lower() if c.isalpha())
        if not row.get("horse_id") or any(w in why for w in NOT_RUN):
            continue
        if type(place) is int and place > 0:
            out[str(row["horse_id"])] = [str(row["horse_id"]), str(row.get("horse") or row["horse_id"]), place]
        elif row.get("casualty"):
            out.setdefault(str(row["horse_id"]), [str(row["horse_id"]), str(row.get("horse") or row["horse_id"]), None])
    return list(out.values())


def courses(api: Api, region: str, wanted: Sequence[str]) -> list[tuple[str, str]]:
    """The id and name of each course that is meant."""
    held = {str(c["course_id"]): str(c.get("name") or c.get("course") or "") for c in api.rows("/courses", region=region) if c.get("course_id")}
    out = []
    for w in wanted:
        hits = [(i, n) for i, n in held.items() if plain(n) == plain(w)] or [(i, n) for i, n in held.items() if plain(w) and plain(w) in plain(n)]
        if len(hits) != 1:
            raise NotFound(f"{w} could be {', '.join(sorted(n for _, n in hits)[:8])}." if hits else f"No course in {region} is called {w}.")
        out.append(hits[0])
    return out


def _months(first: str, last: str) -> Iterator[tuple[str, str]]:
    y, m = int(first[:4]), int(first[5:7])
    while f"{y}-{m:02}-01" <= last:
        yield max(first, f"{y}-{m:02}-01"), min(last, f"{y}-{m:02}-{monthrange(y, m)[1]}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def read(api: Api, held: Held, path: Optional[str], tell: Callable[[int, int], None]) -> None:
    """Every race of the choice that is not held yet. Each goes into the file at once, so a run that is cut off can go on."""
    a, found = held.about, {}
    for first, last in _months(max([a["from"], *(r.date for r in held.races.values())]) if a.get("whole") else a["from"], a["to"]):
        for course in [i for i, _ in a["courses"]] or [None]:
            for r in api.rows("/races/search", region=a["region"], run_type=a["type"], course_id=course, date_from=first, date_to=last, result_available="true"):
                if r.get("race_id") and r["race_id"] not in held.races:
                    found[str(r["race_id"])] = r
    tell(0, len(found))
    f = open(path, "a", encoding="utf-8") if path else None
    try:
        for n, (race, r) in enumerate(sorted(found.items(), key=lambda x: (str(x[1].get("date")), x[0])), 1):
            horses = ran(api.get(f"/races/{urllib.parse.quote(race, safe='')}/result")["data"])
            row = [race, str(r["date"])[:10], str(r.get("course") or ""), horses]
            held.take(row)
            if f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
            tell(n, len(found))
        held.done = True
        if f:
            f.write(json.dumps({"done": a["to"]}) + "\n")
    finally:
        if f:
            f.close()


def begin(path: str, about: dict[str, Any]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps({"holds": "races", **about}, ensure_ascii=False) + "\n")


def load(path: str) -> Held:
    """What the file holds. A last line that was cut off is taken out of the file."""
    opened(path, "races")
    with open(path, "rb") as f:
        text = f.read()
    whole = text[:text.rfind(b"\n") + 1]
    if whole != text:
        os.truncate(path, len(whole))
    lines = [json.loads(x) for x in whole.decode("utf-8").splitlines() if x.strip()]
    held = Held({k: v for k, v in lines[0].items() if k != "holds"})
    for x in lines[1:]:
        if isinstance(x, dict):
            held.about.update(to=x["done"], whole=True)
            held.done = True
        else:
            held.take(x)
    return held
