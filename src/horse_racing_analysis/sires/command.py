"""The sires command."""

from __future__ import annotations

import argparse
import os
from datetime import date
from typing import Any

from ..common import TYPES, Stop, connect
from ..screen import paint, progress, say
from . import read
from .stats import PLACING, WINNING, Kind, interval, report, verdict

ABOUT = "how often the runners of each sire win, with luck taken out"


def add(p: argparse.ArgumentParser) -> None:
    p.add_argument("sire", nargs="?", help="one sire by name, such as Frankel, by year, age, distance and going")
    p.add_argument("--from", dest="first", type=int, metavar="YEAR", help="first year (five whole years)")
    p.add_argument("--to", dest="last", type=int, metavar="YEAR", help="last year (the last whole one)")
    p.add_argument("-b", "--by", choices=tuple(read.VALUES), help="whose runners do better at one distance, or on one going, than elsewhere")
    p.add_argument("-r", "--region", default="GB", help="where the races are run (GB)")
    p.add_argument("-t", "--type", default="Flat", choices=TYPES, help="the type of race (Flat)")
    p.add_argument("-a", "--age", type=int, choices=(2, 3, 4, 5, 6), help="the age of the runners (3, and every age for one sire)")
    p.add_argument("-p", "--placed", action="store_true", help="count the first three, not only the winner")
    p.add_argument("-s", "--sort", choices=("likely", "won", "runs"), default="likely", help="the likely best first, or the most races won, or the most runs (likely)")
    p.add_argument("-n", "--show", type=int, default=15, help="how many sires to print (15)")
    p.add_argument("-f", "--file", help="keep the figures in a file, and use it from then on with no calls")


def years(args: argparse.Namespace, least: int) -> tuple[int, int]:
    last = args.last or date.today().year - 1
    first = args.first or last - 4
    if not (1900 < first <= last <= date.today().year and last - first + 1 >= least):
        raise Stop(f"It takes at least {least} years, the earlier one first, such as --from 2019 --to 2025." if least > 1 else "The earlier year goes first, such as --from 2019 --to 2025.")
    return first, last


def _all(args: argparse.Namespace, kind: Kind) -> dict[str, Any]:
    calls = 0
    if args.file and os.path.isfile(args.file):
        about, rows, cuts, cut = read.load(args.file)
        if args.by and args.by != cut:
            raise Stop(f"{args.file} was read without --by {args.by}. Use another file for that.")
        say(f"Using the figures in {args.file}. Delete it to read them again.")
    else:
        first, last = years(args, 2)
        age, cut = args.age or 3, args.by
        about = f"{age}-year-olds, {args.type}, {args.region}"
        api = connect(args.json)
        rows, cuts = read.read(api, first, last, cut, progress, age_band=age, region=args.region, run_type=args.type)
        calls = api.calls
        say(f"{len({r.sire for r in rows}):,} sires read in {calls:,} calls.")
        if args.file and rows:
            read.keep(args.file, about, rows, cuts, cut)
    if not rows:
        raise Stop("No runners with a known sire came back for those years.")
    return {"about": about, "calls": calls, "by": cut, **report(rows, cuts if cut else [], read.VALUES[cut] if cut else (), kind)}


def _show_all(d: dict[str, Any], n: int, sort: str) -> None:
    order = {"likely": lambda r: 0, "won": lambda r: -r["got"], "runs": lambda r: -r["runs"]}[sort]
    print("\n" + paint("Sires", "blue") + f"   {d['about']}, {d['from']} to {d['to']}: {d['sires']:,} sires with {d['runs']:,} runs, {d['pct']}% {d['counted']}\n")
    print(f"  {'':<28} {'Horses':>7} {'Runs':>7} {'Races':>7} {d['counted'].capitalize():>12} {'Likely':>8}   Probably between")
    for r in sorted(d["table"], key=order)[:n]:
        print(f"  {r['sire']:<28.28} {r['horses']:>7,} {r['runs']:>7,} {r['got']:>7,} {r['pct']:>11}% {r['likely']:>7}%   {r['low']}% and {r['high']}%")
    print("\n  Likely is what is left once luck is taken out: the fewer runs, the nearer to the average.\n")
    x = d["real"]
    if x["low"] is not None:
        print(f"  Sires really differ by about {x['differ']} points in a hundred (probably {x['low']} to {x['high']}).\n")
    if any(g["runs"] for g in d["next_year"]):
        print(f"  {'Sires by the years before':<28} {'Horses':>7} {'Runs':>7} {'The year after':>15}   Probably between")
        for g in d["next_year"]:
            if g["runs"]:
                print(f"  {g['name'].capitalize():<28} {g['horses']:>7,} {g['runs']:>7,} {g['pct']:>14}%   {g['low']}% and {g['high']}%")
        print()
    for s in d["suits"]:
        real = "too few sires to tell how far they differ here" if s["low"] is None else f"sires differ by {s['differ']} points here beyond how good they are (probably {s['low']} to {s['high']})"
        print("  " + paint(s["value"].capitalize(), "blue") + f"   {s['runs']:,} runs, {s['pct']}% {d['counted']}; {real}")
        if s["low"]:
            for r in s["sires_named"][:5]:
                print(f"    {r['sire']:<26.26} {r['runs']:>7,} runs   {r['extra']:+.1f} points   ({r['low']:+.1f} to {r['high']:+.1f})")
        print()
    for line in verdict(d):
        print("  " + line)


def _one(args: argparse.Namespace, kind: Kind) -> dict[str, Any]:
    if args.by or args.file:
        raise Stop("--by and --file are for all sires together. One sire is always split by year, age, distance and going.")
    first, last = years(args, 1)
    api = connect(args.json)
    sire, splits = read.one(api, args.sire, first, last, progress, region=args.region, run_type=args.type, **({"age_band": args.age} if args.age else {}))
    if not splits["year"]:
        raise Stop(f"No runners by {sire} there. Names go as the API writes them, such as Frankel.")
    say(f"Read in {api.calls} calls.")
    out: dict[str, Any] = {"sire": sire, "from": first, "to": last, "region": args.region, "type": args.type, "counted": kind.name, "calls": api.calls, "splits": {}}
    at = 2 if kind is WINNING else 3
    for name, rows in splits.items():
        out["splits"][name] = []
        for r in rows:
            got = r["won"] if at == 2 else r["placed"]
            low, high = interval(got, r["runs"], r["horses"], kind)
            everyone = r["all"]
            out["splits"][name].append({"value": r["value"], "horses": r["horses"], "runs": r["runs"], "got": got, "pct": round(100 * got / r["runs"], 1), "low": low, "high": high,
                                        "all_pct": round(100 * everyone[at] / everyone[1], 1) if everyone else None})
    return out


def _show_one(d: dict[str, Any]) -> None:
    print("\n" + paint(d["sire"], "blue") + f"   {d['type']}, {d['region']}, {d['from']} to {d['to']}\n")
    for name, rows in d["splits"].items():
        print(f"  {name.capitalize():<22} {'Horses':>7} {'Runs':>7} {d['counted'].capitalize():>12}   {'Probably between':<20} All runners")
        for r in rows:
            print(f"  {r['value'].capitalize():<22} {r['horses']:>7,} {r['runs']:>7,} {r['pct']:>11}%   {str(r['low']) + '% and ' + str(r['high']) + '%':<20} {'-' if r['all_pct'] is None else str(r['all_pct']) + '%'}")
        print()


def run(args: argparse.Namespace) -> dict[str, Any]:
    kind = PLACING if args.placed else WINNING
    return _one(args, kind) if args.sire else _all(args, kind)


def show(d: dict[str, Any], args: argparse.Namespace) -> None:
    if args.sire:
        _show_one(d)
    else:
        _show_all(d, args.show, args.sort)
