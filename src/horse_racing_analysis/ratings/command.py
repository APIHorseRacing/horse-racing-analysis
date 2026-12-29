"""The ratings command."""

from __future__ import annotations

import argparse
import os
import urllib.parse
from datetime import date, timedelta
from typing import Any

from ..common import TYPES, Stop, connect
from ..screen import progress, say
from . import read
from .rate import FEW, Book, rested, study

ABOUT = "rate racehorses by the horses they beat, and test the ratings on later races"


def add(p: argparse.ArgumentParser) -> None:
    p.add_argument("-r", "--region", default="HK", help="where the races are run, such as HK, KOR, GB or IRE. HK when left out")
    p.add_argument("--course", action="append", default=[], metavar="NAME", help="only this course. Can be given more than once")
    p.add_argument("-t", "--type", default="Flat", choices=TYPES, help="Flat when left out")
    p.add_argument("--from", dest="first", default=f"{date.today().year - 4}-01-01", metavar="DATE", help="the first day. The start of the year four years back when left out")
    p.add_argument("--to", dest="last", default=(date.today() - timedelta(days=1)).isoformat(), metavar="DATE", help="the last day. Yesterday when left out")
    p.add_argument("-f", "--file", help="keep the races in a file, and use it from then on. A run that was cut off goes on where it was")
    p.add_argument("--update", action="store_true", help="add the races run since the file was read")
    p.add_argument("--test", type=int, default=1, metavar="YEARS", help="judge the ratings on so many last years. 1 when left out")
    p.add_argument("--horse", action="append", default=[], metavar="NAME", help="the rating of this horse. Can be given more than once")
    p.add_argument("--race", metavar="ID", help="rate the horses of one race, past or to come, by the ratings of now")
    p.add_argument("-n", "--show", dest="top", type=int, default=20, metavar="N", help="horses shown. 20 when left out")


def _tell(n: int, of: int) -> None:
    if n == 0 and of:
        say(f"{of:,} races to read, one call each.")
    if of:
        progress(n, of, "races")


def _held(a: argparse.Namespace) -> read.Held:
    old = bool(a.file) and os.path.isfile(a.file)
    if old:
        held = read.load(a.file)
        if held.done and not a.update:
            return held
        api = connect(a.json)
        if a.update:
            held.about["to"] = max(held.about["to"], a.last)
        say(f"{len(held.races):,} races are in {a.file} already.")
    else:
        try:
            first, last = date.fromisoformat(a.first).isoformat(), date.fromisoformat(a.last).isoformat()
        except ValueError:
            raise Stop("--from and --to are days, such as 2022-01-01.") from None
        if first > last:
            raise Stop("--from is after --to.")
        api = connect(a.json)
        region = a.region.upper()
        held = read.Held({"region": region, "type": a.type, "courses": read.courses(api, region, a.course) if a.course else [], "from": first, "to": last})
        if a.file:
            read.begin(a.file, held.about)
    read.read(api, held, a.file, _tell)
    say(f"{len(held.races):,} races held, {api.calls:,} calls made.")
    return held


def _find(names: dict[str, str], wanted: str) -> list[str]:
    """Every horse of that name, since two can share one. Part of a name is enough when only one horse has it."""
    if wanted in names:
        return [wanted]
    same = [i for i, n in names.items() if read.plain(n) == read.plain(wanted)]
    hits = same or [i for i, n in names.items() if read.plain(wanted) and read.plain(wanted) in read.plain(n)]
    if not hits or (not same and len(hits) > 1):
        raise Stop(f"{wanted} could be {', '.join(sorted(names[i] for i in hits)[:8])}." if hits else f"No horse called {wanted} ran in these races.")
    return hits


def _race(a: argparse.Namespace, book: Book, names: dict[str, str]) -> list[dict[str, Any]]:
    found = connect(a.json).get(f"/races/{urllib.parse.quote(a.race, safe='')}/runners")["data"]
    rows = [r for r in (found.get("runners") if isinstance(found, dict) else found) or [] if isinstance(r, dict) and r.get("horse_id")]
    rows = [r for r in rows if "non" not in str(r.get("run_status") or "").lower()]
    had = book.before(str(r["horse_id"]) for r in rows)
    out = [{"horse_id": str(r["horse_id"]), "horse": str(r.get("horse") or names.get(str(r["horse_id"]), "")), "rating": round(had[str(r["horse_id"])]) if str(r["horse_id"]) in book.runs else None, "races": book.runs.get(str(r["horse_id"]), 0)} for r in rows]
    return sorted(out, key=lambda x: (x["rating"] is None, -(x["rating"] or 0), x["horse"]))


def run(a: argparse.Namespace) -> dict[str, Any]:
    if a.test < 1 or a.top < 1:
        raise Stop("--test and --show have to be 1 or more.")
    if a.update and not (a.file and os.path.isfile(a.file)):
        raise Stop("--update needs a --file that holds races.")
    held = _held(a)
    r = study(held.races.values(), test=a.test)
    book = r.pop("book")
    if book is None:
        raise Stop(f"{r['races']:,} races are too few: it takes a first year to fill the ratings, then {FEW} races to learn from and {FEW} to judge on. Go further back with --from, or name fewer courses.")
    latest: dict[str, str] = {}
    for race in held.races.values():
        for h in race.places:
            latest[h] = max(latest.get(h, ""), race.date)

    def row(h: str) -> dict[str, Any]:
        return {"horse_id": h, "horse": held.names[h], "rating": round(book.horses[h]), "races": book.runs[h], "last_race": latest[h]}

    rules = r.pop("rules")
    said = {"region": held.about["region"], "type": held.about["type"], "courses": [n for _, n in held.about["courses"]], "from": min(x.date for x in held.races.values()), **r, "rules": rules.__dict__}
    said["horses"] = len(book.horses)
    # A horse with one or two races has hardly been rated, and one that has not run for half a year may have stopped.
    active = [h for h in book.horses if book.runs[h] >= 3 and rested(latest[h], r["last"]) <= 180]
    said["table"] = [row(h) for h in sorted(active, key=lambda h: (-book.horses[h], h))[:a.top]]
    said["asked"] = [row(h) for w in a.horse for h in _find({h: held.names[h] for h in book.horses}, w)]
    said["race"] = _race(a, book, held.names) if a.race else None
    return said


def _rows(rows: list[dict[str, Any]], count: bool) -> None:
    wide = max((len(x["horse"]) for x in rows), default=0)
    for n, x in enumerate(rows, 1):
        rating = "not rated" if x["rating"] is None else f"{x['rating']:>+9}"
        print(f"  {f'{n:>3}  ' if count else ''}{x['horse']:<{wide}}  {rating}   {x['races']:>3} race{' ' if x['races'] == 1 else 's'}" + (f"   last on {x['last_race']}" if "last_race" in x else ""))


def show(d: dict[str, Any]) -> None:
    where = f"{d['region']}{': ' + ', '.join(d['courses']) if d['courses'] else ''}"
    print(f"{where}, {d['type']}: {d['races']:,} races from {d['from']} to {d['last']}, {d['horses']:,} horses\n")
    print("Highest rated now, among horses with three races or more and one in the last half year. 0 is an average horse")
    _rows(d["table"], True)
    x = d["rules"]
    print(f"\nLearned from the earlier races: a step of {x['step']:.0f} points, {x['first']:.0f} times that in a first race, and new horses begin {100 * x['company']:.0f}% of the way to the average of the horses they meet.")
    print(f"\nTested on the {d['judged']:,} races from {d['first']} to {d['last']}. Each time two horses met that had both run before, {d['pairs']:,} pairs in all, did the higher one finish in front?\n")
    print(f"  {'':<32}   in front   fewer than the ratings")
    for w in d["ways"]:
        print(f"  {w['name']:<32} {100 * w['right']:>9.1f}%" + (f"   {100 * d['range'][0]:.1f} to {100 * d['range'][1]:.1f}% with luck counted" if w["less"] is None else f"   {100 * w['less'][0]:.1f} in 100 ({100 * w['less'][1]:.1f} to {100 * w['less'][2]:.1f})"))
    if d["top"]:
        print(f"\nIn the {d['top']['races']:,} races where every horse had run before, the highest rated won {100 * d['top']['won']:.1f}%. Drawing a name from a hat wins {100 * d['top']['chance']:.1f}%.")
    print("\n  Chance of the higher to be in front     pairs   said   came true")
    for b in d["bands"]:
        print(f"  {b['from']:>3} to {b['to']:>3}%                         {b['pairs']:>10,}   {100 * b['said']:>3.0f}%   {100 * b['came']:>3.0f}%")
    if d["asked"]:
        print()
        _rows(d["asked"], False)
    if d["race"] is not None:
        print("\nThe horses of that race" + ("" if d["race"] else ": none are given"))
        _rows(d["race"], True)
